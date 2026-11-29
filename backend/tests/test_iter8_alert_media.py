# Iteration 8: custom tip alert media (image upload GIF/PNG/JPG/WEBP, audio upload, preset sounds), alert config fields, overlay page
import os
import io
import time
import struct
import subprocess
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from pymongo import MongoClient

BASE_URL = (os.environ.get("EXPO_BACKEND_URL") or os.environ.get("EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
ENV = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
PRESETS = ["milky", "bubble", "chime", "coin", "sparkle", "softbell", "pop"]
STATE = {"media": [], "tips": []}

GIF = b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
PNG = open("/app/tests/sample_qris.png", "rb").read() if os.path.exists("/app/tests/sample_qris.png") else b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"\x00" * 50 + b"\xff\xd9"
WEBP = b"RIFF" + struct.pack("<I", 30) + b"WEBPVP8 " + b"\x00" * 22
WAV = b"RIFF" + struct.pack("<I", 36) + b"WAVEfmt " + b"\x10\x00\x00\x00\x01\x00\x01\x00\x40\x1f\x00\x00\x80\x3e\x00\x00\x02\x00\x10\x00data\x00\x00\x00\x00"
MP3 = b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x00" + b"\x00" * 100
OGG = b"OggS\x00\x02" + b"\x00" * 60
M4A = b"\x00\x00\x00\x20ftypM4A " + b"\x00" * 60


def _token():
    t = datetime.now(timezone.utc)
    return jwt.encode({"sub": "admin", "iat": t, "exp": t + timedelta(hours=2)}, ENV["JWT_SECRET"].strip('"'), algorithm="HS256")


@pytest.fixture(scope="module")
def H():
    return {"Authorization": f"Bearer {_token()}"}


def _db():
    return MongoClient(ENV["MONGO_URL"].strip('"'))[ENV["DB_NAME"].strip('"')]


def _up(H, name, data, ctype="application/octet-stream"):
    r = requests.post(f"{BASE_URL}/api/admin/media", headers=H, files={"file": (name, io.BytesIO(data), ctype)}, timeout=60)
    if r.status_code == 200:
        STATE["media"].append(r.json()["id"])
    return r


def _settings(H):
    return requests.get(f"{BASE_URL}/api/admin/settings", headers=H, timeout=20).json()


def _put_alert(H, **kw):
    a = _settings(H)["alert"]
    a.update(kw)
    return requests.put(f"{BASE_URL}/api/admin/settings", headers=H, json={"alert": a}, timeout=20)


# --- auth guard
def test_media_requires_auth():
    assert requests.get(f"{BASE_URL}/api/admin/media?kind=image").status_code == 401
    assert requests.post(f"{BASE_URL}/api/admin/media", files={"file": ("a.gif", GIF, "image/gif")}).status_code == 401


# --- upload: images
@pytest.mark.parametrize("name,data,ctype", [("TEST_a.gif", GIF, "image/gif"), ("TEST_b.png", PNG, "image/png"),
                                             ("TEST_c.jpg", JPG, "image/jpeg"), ("TEST_d.webp", WEBP, "image/webp")])
def test_upload_image(H, name, data, ctype):
    r = _up(H, name, data)  # sent as octet-stream -> must sniff
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["kind"] == "image" and d["content_type"] == ctype and d["size"] == len(data) and d["name"] == name
    assert set(d) >= {"id", "kind", "name", "content_type", "size", "created_at"}
    g = requests.get(f"{BASE_URL}/api/media/{d['id']}", timeout=30)
    assert g.status_code == 200 and g.content == data and g.headers["content-type"].startswith(ctype)


# --- upload: audio
@pytest.mark.parametrize("name,data,ctype", [("TEST_a.wav", WAV, "audio/wav"), ("TEST_b.mp3", MP3, "audio/mpeg"),
                                             ("TEST_c.ogg", OGG, "audio/ogg"), ("TEST_d.m4a", M4A, "audio/mp4")])
def test_upload_audio(H, name, data, ctype):
    r = _up(H, name, data)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["kind"] == "audio" and d["content_type"] == ctype


# --- rejection
def test_reject_empty_and_bad(H):
    r = _up(H, "TEST_empty.png", b"", "image/png")
    assert r.status_code == 400 and "kosong" in r.json()["detail"].lower()
    r = _up(H, "TEST_x.txt", b"hello world plain text", "text/plain")
    assert r.status_code == 400 and "Format" in r.json()["detail"]
    r = _up(H, "TEST_x.pdf", b"%PDF-1.4 fake", "application/pdf")
    assert r.status_code == 400


def test_reject_spoofed_content_type(H):
    # text bytes claiming to be image/png: magic-byte sniff should reject
    r = _up(H, "TEST_spoof.png", b"<html><script>alert(1)</script></html>", "image/png")
    assert r.status_code == 400, f"spoofed non-image accepted: {r.status_code} {r.text}"


def test_size_limits(H):
    r = _up(H, "TEST_big.wav", WAV + b"\x00" * (5 * 1024 * 1024 + 10))
    assert r.status_code == 400 and "5 MB" in r.json()["detail"]
    r = _up(H, "TEST_big.gif", GIF + b"\x00" * (10 * 1024 * 1024 + 10))
    assert r.status_code == 400 and "10 MB" in r.json()["detail"]


# --- list
def test_list_media(H):
    imgs = requests.get(f"{BASE_URL}/api/admin/media?kind=image", headers=H).json()
    auds = requests.get(f"{BASE_URL}/api/admin/media?kind=audio", headers=H).json()
    assert all(m["kind"] == "image" for m in imgs) and all(m["kind"] == "audio" for m in auds)
    ids = {m["id"] for m in imgs} | {m["id"] for m in auds}
    assert set(STATE["media"]) <= ids
    assert all("_id" not in m and "storage_path" not in m for m in imgs)
    assert requests.get(f"{BASE_URL}/api/admin/media?kind=video", headers=H).status_code == 422


# --- preset sounds
@pytest.mark.parametrize("name", PRESETS)
def test_preset_sound(name):
    r = requests.get(f"{BASE_URL}/api/sounds/{name}.wav")
    assert r.status_code == 200 and r.headers["content-type"].startswith("audio/wav") and r.content[:4] == b"RIFF"


def test_preset_invalid():
    assert requests.get(f"{BASE_URL}/api/sounds/nope.wav").status_code == 422


# --- alert config persistence + validation
def test_alert_config_persist(H):
    img = next(i for i in STATE["media"] if requests.get(f"{BASE_URL}/api/media/{i}").headers["content-type"].startswith("image/gif"))
    aud = next(i for i in STATE["media"] if requests.get(f"{BASE_URL}/api/media/{i}").headers["content-type"].startswith("audio/wav"))
    STATE["img"], STATE["aud"] = img, aud
    r = _put_alert(H, image_id=img, image_size=240, sound_source="custom", sound_id=aud, sound_preset="chime")
    assert r.status_code == 200, r.text
    a = _settings(H)["alert"]
    assert (a["image_id"], a["image_size"], a["sound_source"], a["sound_id"], a["sound_preset"]) == (img, 240, "custom", aud, "chime")
    for bad in [dict(image_size=59), dict(image_size=601), dict(sound_source="x"), dict(sound_preset="boom")]:
        assert _put_alert(H, **bad).status_code == 422, bad


def test_overlay_data_and_page(H):
    s = _settings(H)
    key = s["overlay_key"]
    d = requests.get(f"{BASE_URL}/api/overlay/data/alerts?key={key}&after=9").json()
    assert d["config"]["image_id"] == STATE["img"] and d["config"]["sound_id"] == STATE["aud"]
    html = requests.get(f"{BASE_URL}/api/overlay/alert?key={key}").text
    assert 'id="aimg"' in html and "/api/sounds/" in html and "/api/media/" in html
    t = requests.post(f"{BASE_URL}/api/admin/overlay/test", headers=H)
    assert t.status_code == 200
    STATE["tips"].append(t.json()["id"])


def test_media_after_restart(H):
    subprocess.run(["sudo", "supervisorctl", "restart", "backend"], check=True, capture_output=True)
    for _ in range(30):
        time.sleep(1)
        try:
            if requests.get(f"{BASE_URL}/api/sounds/milky.wav", timeout=5).status_code == 200:
                break
        except Exception:
            pass
    r = requests.get(f"{BASE_URL}/api/media/{STATE['img']}", timeout=60)
    assert r.status_code == 200 and r.content == GIF and r.headers["content-type"].startswith("image/gif")


# --- delete clears references
def test_delete_clears_alert_refs(H):
    for mid in (STATE["img"], STATE["aud"]):
        r = requests.delete(f"{BASE_URL}/api/admin/media/{mid}", headers=H)
        assert r.status_code == 200 and r.json()["ok"] is True
        assert requests.get(f"{BASE_URL}/api/media/{mid}").status_code == 404
    a = _settings(H)["alert"]
    assert a["image_id"] == "" and a["sound_id"] == "" and a["sound_source"] == "preset"
    ids = [m["id"] for m in requests.get(f"{BASE_URL}/api/admin/media?kind=image", headers=H).json()]
    assert STATE["img"] not in ids
    assert requests.delete(f"{BASE_URL}/api/admin/media/does-not-exist", headers=H).status_code == 404


def test_zz_cleanup(H):
    for mid in STATE["media"]:
        requests.delete(f"{BASE_URL}/api/admin/media/{mid}", headers=H)
    if STATE["tips"]:
        _db().tips.delete_many({"id": {"$in": STATE["tips"]}, "is_test": True})
    r = _put_alert(H, image_id="", sound_source="preset", sound_preset="milky", sound_id="", volume=0.8, sound=True)
    assert r.status_code == 200
