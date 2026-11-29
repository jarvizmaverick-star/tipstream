"""QRIS (EMVCo MPM) helpers: decode image, validate, convert static -> dynamic with amount."""
import io

import cv2
import numpy as np
import zxingcpp
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

register_heif_opener()


def crc16(data: str) -> str:
    crc = 0xFFFF
    for ch in data.encode("utf-8"):
        crc ^= ch << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return f"{crc:04X}"


def parse_tlv(payload: str) -> list[tuple[str, str]]:
    out, i = [], 0
    while i < len(payload):
        tag, length = payload[i:i + 2], int(payload[i + 2:i + 4])
        out.append((tag, payload[i + 4:i + 4 + length]))
        i += 4 + length
    return out


def build_tlv(items: list[tuple[str, str]]) -> str:
    return "".join(f"{t}{len(v):02d}{v}" for t, v in items)


def validate(payload: str) -> dict:
    payload = payload.replace("\r", "").replace("\n", "").strip()
    if not payload.startswith("000201"):
        raise ValueError("Bukan kode QRIS (format EMVCo tidak dikenali)")
    try:
        items = parse_tlv(payload)
    except Exception:
        raise ValueError("Struktur QRIS rusak")
    tags = dict(items)
    if "63" not in tags or payload[-4:].upper() != crc16(payload[:-4]):
        raise ValueError("Checksum QRIS tidak valid")
    if "ID.CO.QRIS" not in payload.upper():
        raise ValueError("QR ini bukan QRIS Indonesia")
    return {"merchant_name": tags.get("59", ""), "merchant_city": tags.get("60", ""),
            "is_static": tags.get("01") == "11"}


def to_dynamic(payload: str, amount: int) -> str:
    items = [(t, v) for t, v in parse_tlv(payload.strip()) if t not in ("63", "54")]
    items = [(t, "12" if t == "01" else v) for t, v in items]
    idx = next((i for i, (t, _) in enumerate(items) if t > "54"), len(items))
    items.insert(idx, ("54", str(int(amount))))
    body = build_tlv(items) + "6304"
    return body + crc16(body)


def _load(data: bytes) -> Image.Image:
    if not data:
        raise ValueError("File gambar kosong. Pilih ulang gambar QRIS kamu.")
    try:
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "LA", "P", "PA"):
            img = img.convert("RGBA")
            bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
            bg.alpha_composite(img)
            img = bg
        return img.convert("RGB")
    except Exception:
        try:
            arr = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        except cv2.error:
            arr = None
        if arr is None:
            raise ValueError("Format gambar tidak didukung. Gunakan JPG, PNG, WEBP atau HEIC.")
        return Image.fromarray(cv2.cvtColor(arr, cv2.COLOR_BGR2RGB))


def _scaled(img: Image.Image, max_side: int) -> Image.Image:
    w, h = img.size
    s = max_side / max(w, h)
    return img if s >= 1 else img.resize((int(w * s), int(h * s)), Image.LANCZOS)


def _pick(texts: list[str]) -> str | None:
    for t in texts:
        if t and t.strip().startswith("000201"):
            return t.strip()
    return next((t for t in texts if t), None)


def decode_image(data: bytes) -> str:
    img = _load(data)
    gray = ImageOps.grayscale(img)
    variants = [img, _scaled(img, 2000), _scaled(img, 1200), _scaled(gray, 800),
                ImageOps.autocontrast(gray), ImageOps.invert(gray)]
    if max(img.size) < 600:
        variants.append(img.resize((img.size[0] * 3, img.size[1] * 3), Image.NEAREST))
    found: list[str] = []
    for v in variants:
        try:
            res = zxingcpp.read_barcodes(v, formats=zxingcpp.BarcodeFormat.QRCode, try_rotate=True, try_downscale=True,
                                         try_invert=True)
        except TypeError:
            res = zxingcpp.read_barcodes(v)
        found += [r.text for r in res]
        t = _pick(found)
        if t and t.startswith("000201"):
            return t
    det = cv2.QRCodeDetector()
    for v in variants:
        arr = np.array(v)
        text, _, _ = det.detectAndDecode(arr)
        if text:
            found.append(text)
            if text.strip().startswith("000201"):
                return text.strip()
    t = _pick(found)
    if t:
        return t  # validate() will explain why it is not a QRIS
    raise ValueError("QR code tidak terdeteksi. Pakai screenshot QRIS yang jelas (tidak terpotong) atau tempel kode QRIS secara manual.")
