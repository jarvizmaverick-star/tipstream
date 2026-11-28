"""QRIS (EMVCo MPM) helpers: decode image, validate, convert static -> dynamic with amount."""
import cv2
import numpy as np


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
    payload = payload.strip()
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


def decode_image(data: bytes) -> str:
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Gambar tidak bisa dibaca")
    det = cv2.QRCodeDetector()
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    candidates = [img, gray, cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]]
    h, w = gray.shape
    if max(h, w) > 1600:
        s = 1600 / max(h, w)
        candidates.append(cv2.resize(gray, (int(w * s), int(h * s))))
    if max(h, w) < 800:
        candidates.append(cv2.resize(gray, (w * 2, h * 2), interpolation=cv2.INTER_CUBIC))
    for c in candidates:
        text, _, _ = det.detectAndDecode(c)
        if text:
            return text
    raise ValueError("QR code tidak terdeteksi di gambar. Gunakan gambar QRIS yang jelas.")
