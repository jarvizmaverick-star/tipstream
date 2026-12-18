import asyncio
import io
import os
import logging
import re
import secrets
import time
import uuid
from contextlib import suppress
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal, Optional

import bcrypt
import jwt
import segno
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import HTMLResponse, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, BeforeValidator, Field
from pymongo import ASCENDING, DESCENDING, IndexModel, ReturnDocument
from starlette.middleware.cors import CORSMiddleware

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

import qris  # noqa: E402
import storage  # noqa: E402
import pages  # noqa: E402

client = AsyncIOMotorClient(os.environ['MONGO_URL'])
db = client[os.environ['DB_NAME']]
JWT_SECRET = os.environ['JWT_SECRET']
TOKEN_DAYS = 7
PAY_WINDOW_MIN = 60
_attempts: dict[str, dict] = {}
HEX = r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$"
Hex = Annotated[str, Field(pattern=HEX)]

INDEXES: dict[str, list[IndexModel]] = {
    "tips": [
        IndexModel([("id", ASCENDING)], name="id", unique=True),
        IndexModel([("status", ASCENDING), ("created_at", DESCENDING)], name="status_created"),
        IndexModel([("approved_at", ASCENDING)], name="approved_at"),
    ],
}


async def ensure_indexes() -> None:
    for collection, models in INDEXES.items():
        for model in models:
            try:
                await db[collection].create_indexes([model])
            except Exception as exc:
                logging.getLogger(__name__).error("ensure_indexes(%s): %s", collection, exc)


app = FastAPI()


@app.get("/health", include_in_schema=False)
@app.head("/health", include_in_schema=False)
async def health():
    return {"status": "ok"}


api = APIRouter(prefix="/api")
bearer = HTTPBearer(auto_error=False)


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso(d: datetime) -> str:
    return d.isoformat()


# ---------------- Models ----------------
class AlertConfig(BaseModel):
    template: str = "{name} baru saja tip {amount}"
    show_message: bool = True
    min_amount: int = 1000
    duration: int = 6
    sound: bool = True
    volume: float = 0.8
    bg_from: Hex = "#0A0A0A"
    bg_to: Hex = "#3A3A3A"
    text_color: Hex = "#FFFFFF"
    accent_color: Hex = "#FFFFFF"
    radius: int = 24
    animation: Literal["pop", "slide", "fade"] = "pop"
    idle_anim: Literal["none", "float", "pulse", "shake", "wiggle", "bounce", "glow", "swing"] = "none"
    align_h: Literal["left", "center", "right"] = "center"
    align_v: Literal["top", "center", "bottom"] = "center"
    show_bg: bool = True
    image_id: str = ""
    image_size: int = Field(160, ge=60, le=600)
    sound_source: Literal["preset", "custom"] = "preset"
    sound_preset: Literal["milky", "bubble", "chime", "coin", "sparkle", "softbell", "pop"] = "milky"
    sound_id: str = ""


class GoalConfig(BaseModel):
    title: str = "Goal Live Hari Ini"
    target: int = 500000
    bg_from: Hex = "#0A0A0A"
    bg_to: Hex = "#262626"
    bar_from: Hex = "#FFFFFF"
    bar_to: Hex = "#8A8A8A"
    text_color: Hex = "#FFFFFF"
    show_percent: bool = True
    radius: int = 20
    milestones: list["Milestone"] = Field(default_factory=lambda: [
        Milestone(amount=100000, label="Minum kopi"), Milestone(amount=250000, label="Challenge pedas"),
        Milestone(amount=400000, label="Main 1 jam lagi")])
    celebrate: bool = True
    sound: bool = True
    align_h: Literal["left", "center", "right"] = "center"
    align_v: Literal["top", "center", "bottom"] = "top"


class Milestone(BaseModel):
    amount: int = Field(ge=1)
    label: str = Field("", max_length=40)


class QrConfig(BaseModel):
    title: str = Field("Scan untuk Tip", max_length=40)
    subtitle: str = Field("QRIS · semua e-wallet", max_length=60)
    bg_from: Hex = "#0A0A0A"
    bg_to: Hex = "#2A2A2A"
    text_color: Hex = "#FFFFFF"
    qr_dark: Hex = "#000000"
    qr_light: Hex = "#FFFFFF"
    size: int = Field(220, ge=100, le=600)
    radius: int = 24
    show_link: bool = False
    float_anim: bool = True
    align_h: Literal["left", "center", "right"] = "right"
    align_v: Literal["top", "center", "bottom"] = "bottom"


GoalConfig.model_rebuild()


class MessageConfig(BaseModel):
    enabled: bool = True
    label: str = Field("Pesan untuk streamer", max_length=40)
    placeholder: str = Field("Tulis pesan yang akan muncul di live", max_length=80)
    max_length: int = Field(150, ge=20, le=300)
    min_amount: int = Field(0, ge=0)
    blocked_words: list[str] = Field(default_factory=list)


class Settings(BaseModel):
    creator_name: str = "Creator"
    greeting: str = "Dukung live aku lewat tip ya, makasih banyak!"
    min_amount: int = 1000
    presets: list[int] = [5000, 10000, 25000, 50000, 100000]
    qris_payload: str = ""
    qris_merchant: str = ""
    overlay_key: str = Field(default_factory=lambda: secrets.token_urlsafe(12))
    goal_started_at: str = Field(default_factory=lambda: iso(now()))
    goal_test_at: str = ""
    alert: AlertConfig = Field(default_factory=AlertConfig)
    goal: GoalConfig = Field(default_factory=GoalConfig)
    qr: QrConfig = Field(default_factory=QrConfig)
    message: MessageConfig = Field(default_factory=MessageConfig)


class SettingsUpdate(BaseModel):
    creator_name: Optional[str] = Field(None, min_length=1, max_length=40)
    greeting: Optional[str] = Field(None, max_length=160)
    min_amount: Optional[int] = Field(None, ge=1000)
    presets: Optional[list[int]] = None
    alert: Optional[AlertConfig] = None
    goal: Optional[GoalConfig] = None
    qr: Optional[QrConfig] = None
    message: Optional[MessageConfig] = None


class Tip(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    amount: int
    unique_code: int = 0
    total: int = 0
    message: str = ""
    status: Literal["waiting", "pending", "approved", "rejected"] = "waiting"
    is_test: bool = False
    kind: Literal["tip", "content"] = "tip"
    content_id: str = ""
    content_title: str = ""
    email: str = ""
    created_at: str = Field(default_factory=lambda: iso(now()))
    claimed_at: Optional[str] = None
    approved_at: Optional[str] = None

    @classmethod
    def from_mongo(cls, doc: dict) -> "Tip":
        doc = dict(doc)
        doc.pop("_id", None)
        return cls(**doc)

    def to_mongo(self) -> dict:
        return self.model_dump()


class TipCreate(BaseModel):
    name: str = Field(min_length=1, max_length=30)
    amount: int = Field(ge=1000, le=100_000_000)
    message: str = Field("", max_length=300)


class PinBody(BaseModel):
    pin: str = Field(pattern=r"^\d{6}$")


class ChangePinBody(BaseModel):
    current_pin: str = Field(pattern=r"^\d{6}$")
    new_pin: str = Field(pattern=r"^\d{6}$")


class QrisText(BaseModel):
    payload: str


# ---------------- Helpers ----------------
async def get_settings() -> Settings:
    doc = await db.settings.find_one({"_id": "main"})
    if not doc:
        s = Settings()
        await db.settings.insert_one({"_id": "main", **s.model_dump()})
        return s
    doc.pop("_id", None)
    return Settings(**doc)


async def save_settings(fields: dict) -> Settings:
    await db.settings.update_one({"_id": "main"}, {"$set": fields}, upsert=True)
    return await get_settings()


def hash_pin(pin: str) -> str:
    return bcrypt.hashpw(pin.encode(), bcrypt.gensalt(rounds=12)).decode()


def pin_ok(pin: str, stored: str) -> bool:
    try:
        return bcrypt.checkpw(pin.encode(), stored.encode())
    except (ValueError, TypeError):
        return False


async def require_admin(cred: Annotated[Optional[HTTPAuthorizationCredentials], Depends(bearer)]):
    if not cred:
        raise HTTPException(401, "Sesi tidak ditemukan")
    try:
        payload = jwt.decode(cred.credentials, JWT_SECRET, algorithms=["HS256"])
        if payload.get("sub") != "admin":
            raise jwt.InvalidTokenError()
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Sesi berakhir, masukkan PIN lagi")
    return payload


async def check_overlay_key(key: str) -> Settings:
    s = await get_settings()
    if not secrets.compare_digest(key, s.overlay_key):
        raise HTTPException(403, "Overlay key salah")
    return s


async def goal_progress(s: Settings) -> int:
    pipeline = [
        {"$match": {"status": "approved", "is_test": False, "kind": {"$ne": "content"}, "approved_at": {"$gte": s.goal_started_at}}},
        {"$group": {"_id": None, "sum": {"$sum": "$amount"}}},
    ]
    res = await db.tips.aggregate(pipeline).to_list(1)
    return res[0]["sum"] if res else 0


def qr_data_uri(data: str, scale: int = 8) -> str:
    return segno.make(data, error="m").png_data_uri(scale=scale, border=2)


# ---------------- Auth ----------------
@api.post("/auth/login")
async def login(body: PinBody):
    st = _attempts.get("admin", {"n": 0, "until": 0.0})
    if st["until"] > time.time():
        raise HTTPException(429, f"Terlalu banyak percobaan. Coba lagi dalam {int(st['until'] - time.time()) + 1} detik")
    admin = await db.admin.find_one({"_id": "admin"})
    if not admin or not pin_ok(body.pin, admin["pin_hash"]):
        st["n"] += 1
        if st["n"] >= 5:
            st = {"n": 0, "until": time.time() + 60}
        _attempts["admin"] = st
        raise HTTPException(401, "PIN salah")
    _attempts.pop("admin", None)
    t = now()
    token = jwt.encode({"sub": "admin", "iat": t, "exp": t + timedelta(days=TOKEN_DAYS)}, JWT_SECRET, algorithm="HS256")
    return {"access_token": token, "token_type": "bearer"}


@api.post("/auth/change-pin")
async def change_pin(body: ChangePinBody, _=Depends(require_admin)):
    admin = await db.admin.find_one({"_id": "admin"})
    if not admin or not pin_ok(body.current_pin, admin["pin_hash"]):
        raise HTTPException(401, "PIN lama salah")
    await db.admin.update_one({"_id": "admin"}, {"$set": {"pin_hash": hash_pin(body.new_pin)}})
    return {"ok": True}


@api.get("/auth/me")
async def me(_=Depends(require_admin)):
    return {"ok": True}


# ---------------- Admin ----------------
def public_base(request: Request) -> str:
    h = request.headers
    proto = (h.get("x-forwarded-proto") or request.url.scheme or "https").split(",")[0].strip()
    host = (h.get("x-forwarded-host") or h.get("host") or request.url.netloc).split(",")[0].strip()
    if not host.startswith(("localhost", "127.", "0.0.0.0")):
        proto = "https"
    return f"{proto}://{host}"


@api.get("/admin/links")
async def admin_links(request: Request, _=Depends(require_admin)):
    s = await get_settings()
    base = public_base(request)
    k = s.overlay_key
    return {"base": base, "tip_url": f"{base}/api/tip", "alert_url": f"{base}/api/overlay/alert?key={k}",
            "goal_url": f"{base}/api/overlay/goal?key={k}", "qr_url": f"{base}/api/overlay/qr?key={k}", "content_url": f"{base}/api/konten",
            "is_preview": "preview.emergentagent.com" in base}


@api.get("/admin/settings", response_model=Settings)
async def admin_settings(_=Depends(require_admin)):
    return await get_settings()


@api.put("/admin/settings", response_model=Settings)
async def update_settings(body: SettingsUpdate, _=Depends(require_admin)):
    fields = body.model_dump(exclude_none=True)
    if "alert" in fields:
        for k, kind in (("image_id", "image"), ("sound_id", "audio")):
            mid = fields["alert"].get(k)
            if mid and not await db.media.find_one({"id": mid, "kind": kind, "deleted": False}):
                raise HTTPException(400, "File media tidak ditemukan")
    if "presets" in fields:
        fields["presets"] = sorted({p for p in fields["presets"] if 1000 <= p <= 100_000_000})[:6]
    if "message" in fields:
        fields["message"]["blocked_words"] = sorted({w.strip().lower() for w in fields["message"]["blocked_words"] if w.strip()})[:100]
    if "goal" in fields:
        ms = {m["amount"]: m for m in fields["goal"]["milestones"] if m["amount"] < fields["goal"]["target"]}
        fields["goal"]["milestones"] = [ms[k] for k in sorted(ms)][:8]
    return await save_settings(fields)


@api.post("/admin/qris", response_model=Settings)
async def upload_qris(image: UploadFile = File(...), _=Depends(require_admin)):
    data = await image.read()
    if len(data) > 15 * 1024 * 1024:
        raise HTTPException(400, "Ukuran gambar maksimal 15 MB")
    try:
        payload = (await run_in_threadpool(qris.decode_image, data)).replace("\r", "").replace("\n", "").strip()
        info = qris.validate(payload)
    except ValueError as e:
        logging.getLogger("qris").warning("QRIS upload failed (%s, %d bytes, %s): %s", image.content_type, len(data), image.filename, e)
        raise HTTPException(400, str(e))
    return await save_settings({"qris_payload": payload, "qris_merchant": info["merchant_name"]})


@api.post("/admin/qris/text", response_model=Settings)
async def set_qris_text(body: QrisText, _=Depends(require_admin)):
    try:
        payload = body.payload.replace("\r", "").replace("\n", "").strip()
        info = qris.validate(payload)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return await save_settings({"qris_payload": payload, "qris_merchant": info["merchant_name"]})


@api.post("/admin/overlay/rotate-key", response_model=Settings)
async def rotate_key(_=Depends(require_admin)):
    return await save_settings({"overlay_key": secrets.token_urlsafe(12)})


@api.get("/admin/tips", response_model=list[Tip])
async def list_tips(status: Literal["pending", "approved", "rejected", "waiting"] = "pending",
                    limit: int = Query(100, ge=1, le=300), _=Depends(require_admin)):
    sort_key = "claimed_at" if status == "pending" else "created_at"
    docs = await db.tips.find({"status": status, "is_test": False}).sort(sort_key, -1).limit(limit).to_list(limit)
    return [Tip.from_mongo(d) for d in docs]


async def _decide(tip_id: str, approve: bool) -> Tip:
    doc = await db.tips.find_one({"id": tip_id})
    if not doc:
        raise HTTPException(404, "Tip tidak ditemukan")
    if doc["status"] not in ("pending", "waiting"):
        raise HTTPException(400, "Tip sudah diproses")
    upd = {"status": "approved", "approved_at": iso(now())} if approve else {"status": "rejected"}
    await db.tips.update_one({"id": tip_id}, {"$set": upd})
    return Tip.from_mongo({**doc, **upd})


@api.post("/admin/tips/{tip_id}/approve", response_model=Tip)
async def approve(tip_id: str, _=Depends(require_admin)):
    return await _decide(tip_id, True)


@api.post("/admin/tips/{tip_id}/reject", response_model=Tip)
async def reject(tip_id: str, _=Depends(require_admin)):
    return await _decide(tip_id, False)


@api.delete("/admin/tips/{tip_id}")
async def delete_tip(tip_id: str, _=Depends(require_admin)):
    res = await db.tips.delete_one({"id": tip_id})
    if not res.deleted_count:
        raise HTTPException(404, "Tip tidak ditemukan")
    return {"ok": True}


@api.post("/admin/tips/{tip_id}/move-to-pending", response_model=Tip)
async def move_to_pending(tip_id: str, _=Depends(require_admin)):
    upd = {"status": "pending", "claimed_at": iso(now()), "moved_by_admin": True}
    res = await db.tips.update_one({"id": tip_id, "status": "waiting"}, {"$set": upd})
    doc = await db.tips.find_one({"id": tip_id})
    if not doc:
        raise HTTPException(404, "Tip tidak ditemukan")
    if not res.modified_count and doc["status"] != "pending":
        raise HTTPException(400, "Tip sudah diproses")
    doc.pop("moved_by_admin", None)
    return Tip.from_mongo(doc)


@api.get("/admin/stats")
async def stats(_=Depends(require_admin)):
    s = await get_settings()
    pending = await db.tips.count_documents({"status": "pending", "is_test": False})
    start = now().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(hours=7)
    res = await db.tips.aggregate([
        {"$match": {"status": "approved", "is_test": False, "approved_at": {"$gte": iso(start)}}},
        {"$group": {"_id": None, "sum": {"$sum": "$amount"}, "n": {"$sum": 1}}},
    ]).to_list(1)
    return {"pending": pending, "today_total": res[0]["sum"] if res else 0, "today_count": res[0]["n"] if res else 0,
            "goal_current": await goal_progress(s), "goal_target": s.goal.target}


def _month_expr():
    return {"$dateToString": {"format": "%Y-%m", "timezone": "Asia/Jakarta",
                              "date": {"$dateFromString": {"dateString": "$created_at"}}}}


@api.get("/admin/history/months")
async def history_months(_=Depends(require_admin)):
    rows = await db.tips.aggregate([
        {"$match": {"status": {"$in": ["approved", "rejected"]}, "is_test": False}},
        {"$group": {"_id": _month_expr(),
                    "total": {"$sum": {"$cond": [{"$eq": ["$status", "approved"]}, "$amount", 0]}},
                    "count": {"$sum": {"$cond": [{"$eq": ["$status", "approved"]}, 1, 0]}},
                    "rejected": {"$sum": {"$cond": [{"$eq": ["$status", "rejected"]}, 1, 0]}}}},
        {"$sort": {"_id": -1}},
    ]).to_list(240)
    return [{"month": r["_id"], "total": r["total"], "count": r["count"], "rejected": r["rejected"]} for r in rows]


@api.get("/admin/history")
async def history(month: str = Query(..., pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
                  status: Literal["approved", "rejected"] = "approved", _=Depends(require_admin)):
    docs = await db.tips.aggregate([
        {"$match": {"status": status, "is_test": False}},
        {"$addFields": {"_m": _month_expr()}},
        {"$match": {"_m": month}},
        {"$sort": {"created_at": -1}},
        {"$limit": 2000},
    ]).to_list(2000)
    tips = [Tip.from_mongo({k: v for k, v in d.items() if k != "_m"}) for d in docs]
    top: dict[str, int] = {}
    for t in tips:
        top[t.name] = top.get(t.name, 0) + t.amount
    best = max(top.items(), key=lambda x: x[1]) if top else None
    total = sum(t.amount for t in tips)
    return {"month": month, "status": status, "total": total, "count": len(tips),
            "average": total // len(tips) if tips else 0,
            "top_supporter": {"name": best[0], "total": best[1]} if best else None,
            "tips": [t.model_dump() for t in tips]}


IMAGE_TYPES = {"image/gif": "gif", "image/png": "png", "image/jpeg": "jpg", "image/jpg": "jpg", "image/webp": "webp"}
AUDIO_TYPES = {"audio/mpeg": "mp3", "audio/mp3": "mp3", "audio/wav": "wav", "audio/x-wav": "wav", "audio/wave": "wav",
               "audio/ogg": "ogg", "audio/mp4": "m4a", "audio/x-m4a": "m4a", "audio/aac": "aac", "audio/m4a": "m4a"}
EXT_TYPES = {"gif": "image/gif", "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp",
             "mp3": "audio/mpeg", "wav": "audio/wav", "ogg": "audio/ogg", "m4a": "audio/mp4", "aac": "audio/aac"}
MAX_IMAGE, MAX_AUDIO = 10 * 1024 * 1024, 5 * 1024 * 1024
_media_cache: dict[str, tuple[bytes, str]] = {}


def _sniff(data: bytes) -> Optional[str]:
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "audio/wav"
    if data[:3] == b"ID3" or (len(data) > 1 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return "audio/mpeg"
    if data[:4] == b"OggS":
        return "audio/ogg"
    if data[4:8] == b"ftyp":
        if data[8:12] in (b"heic", b"heix", b"mif1", b"msf1", b"hevc", b"heim", b"heis", b"avif"):
            return "image/heic"
        return "audio/mp4"
    return None


class Media(BaseModel):
    id: str
    kind: Literal["image", "audio"]
    name: str
    content_type: str
    size: int
    created_at: str


@api.post("/admin/media", response_model=Media)
async def upload_media(file: UploadFile = File(...), _=Depends(require_admin)):
    data = await file.read()
    logging.getLogger("media").info("media upload: name=%s type=%s size=%d head=%r", file.filename, file.content_type, len(data), data[:16])
    if not data:
        raise HTTPException(400, "File kosong")
    ctype = _sniff(data) or ""
    if ctype == "image/heic":
        try:
            def _to_jpeg(b: bytes) -> bytes:
                from PIL import Image as _I, ImageOps as _O
                im = _O.exif_transpose(_I.open(io.BytesIO(b))).convert("RGB")
                out = io.BytesIO()
                im.save(out, "JPEG", quality=90)
                return out.getvalue()
            data = await run_in_threadpool(_to_jpeg, data)
            ctype = "image/jpeg"
        except Exception:
            raise HTTPException(400, "Gambar HEIC tidak bisa dibaca, coba format JPG/PNG")
    if ctype in IMAGE_TYPES:
        kind, ext, limit = "image", IMAGE_TYPES[ctype], MAX_IMAGE
    elif ctype in AUDIO_TYPES:
        kind, ext, limit = "audio", AUDIO_TYPES[ctype], MAX_AUDIO
    else:
        raise HTTPException(400, "Format tidak didukung. Gambar: GIF/PNG/JPG. Suara: MP3/WAV/OGG/M4A.")
    if len(data) > limit:
        raise HTTPException(400, f"Ukuran maksimal {limit // (1024 * 1024)} MB")
    mid = str(uuid.uuid4())
    path = f"{storage.APP_NAME}/uploads/admin/{mid}.{ext}"
    try:
        res = await run_in_threadpool(storage.put_object, path, data, ctype)
    except Exception as e:
        code = getattr(getattr(e, "response", None), "status_code", None)
        logging.getLogger("storage").error("upload failed: %s", e)
        raise HTTPException(402 if code == 402 else 502, "Kuota penyimpanan habis" if code == 402 else "Gagal menyimpan file, coba lagi")
    m = Media(id=mid, kind=kind, name=(file.filename or f"{kind}.{ext}")[:80], content_type=ctype, size=len(data),
              created_at=iso(now()))
    await db.media.insert_one({**m.model_dump(), "storage_path": res["path"], "deleted": False})
    _media_cache[mid] = (data, ctype)
    return m


@api.get("/admin/media", response_model=list[Media])
async def list_media(kind: Literal["image", "audio"], _=Depends(require_admin)):
    docs = await db.media.find({"kind": kind, "deleted": False}, {"_id": 0}).sort("created_at", -1).to_list(100)
    return [Media(**d) for d in docs]


@api.delete("/admin/media/{mid}")
async def delete_media(mid: str, _=Depends(require_admin)):
    res = await db.media.update_one({"id": mid, "deleted": False}, {"$set": {"deleted": True}})
    if not res.matched_count:
        raise HTTPException(404, "File tidak ditemukan")
    s = await get_settings()
    upd = {}
    if s.alert.image_id == mid:
        upd["alert.image_id"] = ""
    if s.alert.sound_id == mid:
        upd["alert.sound_id"] = ""
        upd["alert.sound_source"] = "preset"
    if upd:
        await save_settings(upd)
    await db.contents.update_many({"thumbnail_id": mid}, {"$set": {"thumbnail_id": ""}})
    _media_cache.pop(mid, None)
    return {"ok": True}


@api.get("/media/{mid}")
async def get_media(mid: str):
    hit = _media_cache.get(mid)
    if not hit:
        doc = await db.media.find_one({"id": mid, "deleted": False})
        if not doc:
            raise HTTPException(404, "File tidak ditemukan")
        try:
            data, _ct = await run_in_threadpool(storage.get_object, doc["storage_path"])
        except Exception:
            raise HTTPException(502, "Gagal memuat file")
        hit = (data, doc["content_type"])
        if sum(len(v[0]) for v in _media_cache.values()) < 80 * 1024 * 1024:
            _media_cache[mid] = hit
    return Response(hit[0], media_type=hit[1], headers={"Cache-Control": "public, max-age=31536000, immutable"})


SOUND_DIR = ROOT_DIR / "sounds"


@api.get("/sounds/{name}.wav")
async def preset_sound(name: Literal["milky", "bubble", "chime", "coin", "sparkle", "softbell", "pop"]):
    return Response((SOUND_DIR / f"{name}.wav").read_bytes(), media_type="audio/wav",
                    headers={"Cache-Control": "public, max-age=86400"})


@api.post("/admin/overlay/test", response_model=Tip)
async def test_alert(_=Depends(require_admin)):
    s = await get_settings()
    amt = max(s.alert.min_amount, 25000)
    tip = Tip(name="Penonton Setia", amount=amt, total=amt, message="Ini contoh tip alert. Semangat live-nya!",
              status="approved", is_test=True, approved_at=iso(now()))
    await db.tips.insert_one(tip.to_mongo())
    return tip


@api.post("/admin/goal/reset", response_model=Settings)
async def reset_goal(_=Depends(require_admin)):
    return await save_settings({"goal_started_at": iso(now())})


@api.post("/admin/goal/test-celebration", response_model=Settings)
async def test_celebration(_=Depends(require_admin)):
    return await save_settings({"goal_test_at": iso(now())})


@api.get("/qr")
async def qr_png(data: str = Query(..., max_length=1000), scale: int = Query(10, ge=2, le=20),
                 dark: str = Query("#000000", pattern=HEX), light: str = Query("#FFFFFF", pattern=HEX)):
    buf = io.BytesIO()
    segno.make(data, error="m").save(buf, kind="png", scale=scale, border=2, dark=dark, light=light)
    return Response(buf.getvalue(), media_type="image/png")


# ---------------- Public ----------------
@api.get("/public/profile")
async def public_profile():
    s = await get_settings()
    return {"creator_name": s.creator_name, "greeting": s.greeting, "min_amount": s.min_amount,
            "presets": s.presets, "qris_ready": bool(s.qris_payload), "merchant": s.qris_merchant,
            "message": s.message.model_dump(exclude={"blocked_words"}),
            "alert": s.alert.model_dump(include={"template", "show_message", "bg_from", "bg_to", "text_color",
                                                 "accent_color", "radius", "min_amount"})}


def clean_message(s: Settings, amount: int, text: str) -> str:
    m = s.message
    text = " ".join(text.split())
    if not text:
        return ""
    if not m.enabled:
        return ""
    if amount < m.min_amount:
        raise HTTPException(400, f"Pesan kustom hanya untuk tip minimal Rp {m.min_amount:,}".replace(",", "."))
    if len(text) > m.max_length:
        raise HTTPException(400, f"Pesan maksimal {m.max_length} karakter")
    return censor(m.blocked_words, text)


def censor(words: list[str], text: str) -> str:
    for w in words:
        w = w.strip()
        if w:
            text = re.sub(rf"(?<!\w){re.escape(w)}(?!\w)", "*" * len(w), text, flags=re.IGNORECASE)
    return text


UNIQUE_CODE_MAX = 50


async def next_unique_code() -> int:
    """Sequential unique code 1..50 following tip order, then wraps back to 1 (atomic)."""
    doc = await db.counters.find_one_and_update(
        {"_id": "unique_code"}, {"$inc": {"seq": 1}}, upsert=True, return_document=ReturnDocument.AFTER)
    return (doc["seq"] - 1) % UNIQUE_CODE_MAX + 1


@api.post("/public/tips")
async def create_tip(body: TipCreate):
    s = await get_settings()
    if not s.qris_payload:
        raise HTTPException(400, "Creator belum mengatur QRIS")
    if body.amount < s.min_amount:
        raise HTTPException(400, f"Minimal tip Rp {s.min_amount:,}".replace(",", "."))
    code = await next_unique_code()
    tip = Tip(name=censor(s.message.blocked_words, " ".join(body.name.split())), amount=body.amount, unique_code=code, total=body.amount + code,
              message=clean_message(s, body.amount, body.message))
    await db.tips.insert_one(tip.to_mongo())
    payload = qris.to_dynamic(s.qris_payload, tip.total)
    expires = datetime.fromisoformat(tip.created_at) + timedelta(minutes=PAY_WINDOW_MIN)
    return {"tip": tip.model_dump(), "qr": qr_data_uri(payload), "merchant": s.qris_merchant,
            "expires_at": iso(expires)}


# ---------------- Konten (paid content) ----------------
EMAIL_RE = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class ContentIn(BaseModel):
    thumbnail_id: str = ""
    title: str = Field(min_length=1, max_length=80)
    caption: str = Field("", max_length=140)
    description: str = Field("", max_length=2000)
    price: int = Field(ge=1000, le=100_000_000)
    drive_link: str = Field(min_length=8, max_length=500, pattern=r"^https?://")
    active: bool = True


class Content(ContentIn):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: str = Field(default_factory=lambda: iso(now()))


PUBLIC_CONTENT_FIELDS = {"_id": 0, "id": 1, "thumbnail_id": 1, "title": 1, "caption": 1, "description": 1, "price": 1}


async def _check_thumb(tid: str):
    if tid and not await db.media.find_one({"id": tid, "kind": "image", "deleted": False}):
        raise HTTPException(400, "Thumbnail tidak ditemukan")


@api.get("/admin/contents", response_model=list[Content])
async def admin_contents(_=Depends(require_admin)):
    docs = await db.contents.find({}, {"_id": 0}).sort("created_at", -1).to_list(500)
    return [Content(**d) for d in docs]


@api.post("/admin/contents", response_model=Content)
async def create_content(body: ContentIn, _=Depends(require_admin)):
    await _check_thumb(body.thumbnail_id)
    c = Content(**body.model_dump())
    await db.contents.insert_one(c.model_dump())
    return c


@api.put("/admin/contents/{cid}", response_model=Content)
async def update_content(cid: str, body: ContentIn, _=Depends(require_admin)):
    await _check_thumb(body.thumbnail_id)
    res = await db.contents.update_one({"id": cid}, {"$set": body.model_dump()})
    if not res.matched_count:
        raise HTTPException(404, "Konten tidak ditemukan")
    return Content(**await db.contents.find_one({"id": cid}, {"_id": 0}))


@api.delete("/admin/contents/{cid}")
async def delete_content(cid: str, _=Depends(require_admin)):
    res = await db.contents.delete_one({"id": cid})
    if not res.deleted_count:
        raise HTTPException(404, "Konten tidak ditemukan")
    return {"ok": True}


@api.get("/public/contents")
async def public_contents():
    s = await get_settings()
    docs = await db.contents.find({"active": True}, PUBLIC_CONTENT_FIELDS).sort("created_at", -1).to_list(500)
    return {"creator_name": s.creator_name, "qris_ready": bool(s.qris_payload), "contents": docs}


class BuyBody(BaseModel):
    name: str = Field(min_length=1, max_length=30)
    email: Annotated[str, BeforeValidator(lambda v: v.strip() if isinstance(v, str) else v),
                     Field(min_length=5, max_length=120, pattern=EMAIL_RE)]


@api.post("/public/contents/{cid}/buy")
async def buy_content(cid: str, body: BuyBody):
    s = await get_settings()
    if not s.qris_payload:
        raise HTTPException(400, "Creator belum mengatur QRIS")
    c = await db.contents.find_one({"id": cid, "active": True}, {"_id": 0})
    if not c:
        raise HTTPException(404, "Konten tidak tersedia")
    code = await next_unique_code()
    tip = Tip(name=censor(s.message.blocked_words, " ".join(body.name.split())), amount=c["price"], unique_code=code,
              total=c["price"] + code, kind="content", content_id=cid, content_title=c["title"],
              email=body.email.strip().lower())
    await db.tips.insert_one(tip.to_mongo())
    payload = qris.to_dynamic(s.qris_payload, tip.total)
    expires = datetime.fromisoformat(tip.created_at) + timedelta(minutes=PAY_WINDOW_MIN)
    return {"tip": tip.model_dump(), "qr": qr_data_uri(payload), "merchant": s.qris_merchant, "expires_at": iso(expires)}


@api.get("/konten", response_class=HTMLResponse)
async def content_page():
    return HTMLResponse(pages.CONTENT_PAGE)


@api.post("/public/tips/{tip_id}/paid")
async def claim_paid(tip_id: str):
    doc = await db.tips.find_one({"id": tip_id})
    if not doc:
        raise HTTPException(404, "Tip tidak ditemukan")
    res = await db.tips.update_one({"id": tip_id, "status": "waiting"},
                                   {"$set": {"status": "pending", "claimed_at": iso(now())}})
    doc = await db.tips.find_one({"id": tip_id})
    return {"status": doc["status"], "updated": res.modified_count == 1}


@api.get("/public/tips/{tip_id}")
async def tip_status(tip_id: str):
    doc = await db.tips.find_one({"id": tip_id}, {"_id": 0, "status": 1})
    if not doc:
        raise HTTPException(404, "Tip tidak ditemukan")
    return {"status": doc["status"]}


# ---------------- Overlay data ----------------
@api.get("/overlay/data/alerts")
async def overlay_alerts(key: str, after: str):
    s = await check_overlay_key(key)
    docs = await db.tips.find({"status": "approved", "approved_at": {"$gt": after}, "kind": {"$ne": "content"},
                               "$or": [{"amount": {"$gte": s.alert.min_amount}}, {"is_test": True}]}
                              ).sort("approved_at", 1).limit(20).to_list(20)
    tips = [Tip.from_mongo(d) for d in docs]
    return {"config": s.alert.model_dump(), "server_time": iso(now()),
            "alerts": [{"id": t.id, "name": t.name, "amount": t.amount, "message": t.message,
                        "approved_at": t.approved_at} for t in tips]}


@api.get("/overlay/data/goal")
async def overlay_goal(key: str):
    s = await check_overlay_key(key)
    return {"config": s.goal.model_dump(), "current": await goal_progress(s), "test_at": s.goal_test_at}


@api.get("/overlay/data/qr")
async def overlay_qr(key: str):
    s = await check_overlay_key(key)
    return {"config": s.qr.model_dump(), "creator_name": s.creator_name}


# ---------------- HTML pages ----------------
@api.get("/tip", response_class=HTMLResponse)
async def tip_page():
    return HTMLResponse(pages.TIP_PAGE)


@api.get("/overlay/alert", response_class=HTMLResponse)
async def overlay_alert_page(key: str):
    await check_overlay_key(key)
    return HTMLResponse(pages.ALERT_PAGE)


@api.get("/overlay/goal", response_class=HTMLResponse)
async def overlay_goal_page(key: str):
    await check_overlay_key(key)
    return HTMLResponse(pages.GOAL_PAGE)


@api.get("/overlay/qr", response_class=HTMLResponse)
async def overlay_qr_page(key: str):
    await check_overlay_key(key)
    return HTMLResponse(pages.QR_PAGE)


app.include_router(api)
app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')


@app.on_event("startup")
async def startup():
    app.state.index_task = asyncio.create_task(ensure_indexes())
    if not await db.admin.find_one({"_id": "admin"}):
        await db.admin.insert_one({"_id": "admin", "pin_hash": hash_pin("123456")})
    await get_settings()
    try:
        await run_in_threadpool(storage.init_storage)
    except Exception as e:
        logging.getLogger("storage").error("init failed: %s", e)


@app.on_event("shutdown")
async def shutdown_db_client():
    app.state.index_task.cancel()
    with suppress(asyncio.CancelledError):
        await app.state.index_task
    client.close()
