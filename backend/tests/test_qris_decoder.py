# QRIS upload/decoder regression tests (iteration 4): real photos, HEIC, inverted, large, errors, manual text, dynamic QR
import base64
import io
import os
import time

import pytest
import requests
import zxingcpp
from PIL import Image
from pymongo import MongoClient

import sys
sys.path.insert(0, "/app/backend")
import qris  # noqa: E402

BASE_URL = os.environ.get("EXPO_BACKEND_URL").rstrip("/")
PIN = "123456"
T = "/app/tests"
PHOTO_PAYLOAD = open(f"{T}/sample_qris_photo_payload.txt").read().strip()
SAMPLE_PAYLOAD = zxingcpp.read_barcodes(Image.open(f"{T}/sample_qris.png"))[0].text.strip()


@pytest.fixture(scope="module")
def s():
    return requests.Session()


@pytest.fixture(scope="module")
def auth(s):
    r = s.post(f"{BASE_URL}/api/auth/login", json={"pin": PIN})
    if r.status_code != 200:
        tok = os.environ.get("TEST_ADMIN_TOKEN")  # fallback when PIN was changed by someone else
        if not tok:
            pytest.skip("login failed")
        return {"Authorization": f"Bearer {tok}"}
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="module", autouse=True)
def restore(s, auth):
    yield
    with open(f"{T}/sample_qris.png", "rb") as f:
        r = s.post(f"{BASE_URL}/api/admin/qris", headers=auth, files={"image": ("q.png", f, "image/png")})
    assert r.status_code == 200 and r.json()["qris_merchant"] == "TIPSTREAM TEST"


def upload(s, auth, path, mime):
    with open(path, "rb") as f:
        t0 = time.time()
        r = s.post(f"{BASE_URL}/api/admin/qris", headers=auth,
                   files={"image": (os.path.basename(path), f, mime)}, timeout=90)
    print(f"{path}: {r.status_code} in {time.time() - t0:.2f}s")
    return r


# --- Image uploads that must succeed ---
@pytest.mark.parametrize("fname,mime,merchant,expected", [
    ("sample_qris.png", "image/png", "TIPSTREAM TEST", SAMPLE_PAYLOAD),
    ("sample_qris_photo.jpg", "image/jpeg", "WARUNG KOPI SENJA", PHOTO_PAYLOAD),
    ("sample_qris_photo.heic", "image/heic", "WARUNG KOPI SENJA", PHOTO_PAYLOAD),
    ("sample_qris_inverted.png", "image/png", None, None),
    ("sample_qris_large.jpg", "image/jpeg", None, None),
])
def test_upload_ok(s, auth, fname, mime, merchant, expected):
    r = upload(s, auth, f"{T}/{fname}", mime)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["qris_payload"].startswith("000201")
    qris.validate(d["qris_payload"])
    if merchant:
        assert d["qris_merchant"] == merchant
    if expected:
        assert d["qris_payload"] == expected
    # persisted
    g = s.get(f"{BASE_URL}/api/admin/settings", headers=auth).json()
    assert g["qris_payload"] == d["qris_payload"] and g["qris_merchant"] == d["qris_merchant"]


def test_heic_with_octet_stream_mime(s, auth):
    r = upload(s, auth, f"{T}/sample_qris_photo.heic", "application/octet-stream")
    assert r.status_code == 200 and r.json()["qris_merchant"] == "WARUNG KOPI SENJA"


# --- Error cases ---
def test_non_qr_image(s, auth):
    buf = io.BytesIO()
    Image.new("RGB", (400, 400), (200, 120, 40)).save(buf, "PNG")
    r = s.post(f"{BASE_URL}/api/admin/qris", headers=auth, files={"image": ("x.png", buf.getvalue(), "image/png")})
    assert r.status_code == 400 and "QR code tidak terdeteksi" in r.json()["detail"]


def test_url_qr(s, auth):
    png = s.get(f"{BASE_URL}/api/qr", params={"data": "https://example.com"}).content
    r = s.post(f"{BASE_URL}/api/admin/qris", headers=auth, files={"image": ("x.png", png, "image/png")})
    assert r.status_code == 400 and "Bukan kode QRIS" in r.json()["detail"]


def test_corrupt_bytes(s, auth):
    r = s.post(f"{BASE_URL}/api/admin/qris", headers=auth, files={"image": ("x.jpg", b"\xff\xd8garbage" * 10, "image/jpeg")})
    assert r.status_code == 400 and "Format gambar tidak didukung" in r.json()["detail"]


def test_empty_file(s, auth):
    r = s.post(f"{BASE_URL}/api/admin/qris", headers=auth, files={"image": ("x.png", b"", "image/png")})
    assert r.status_code == 400, r.text


def test_upload_requires_auth(s):
    with open(f"{T}/sample_qris.png", "rb") as f:
        r = s.post(f"{BASE_URL}/api/admin/qris", files={"image": ("q.png", f, "image/png")})
    assert r.status_code == 401


# --- Manual text fallback ---
def test_text_with_whitespace(s, auth):
    r = s.post(f"{BASE_URL}/api/admin/qris/text", headers=auth, json={"payload": "  " + PHOTO_PAYLOAD + "\r\n  \n"})
    assert r.status_code == 200, r.text
    assert r.json()["qris_payload"] == PHOTO_PAYLOAD and r.json()["qris_merchant"] == "WARUNG KOPI SENJA"


def test_text_bad_crc(s, auth):
    bad = PHOTO_PAYLOAD[:-4] + ("0000" if PHOTO_PAYLOAD[-4:] != "0000" else "1111")
    r = s.post(f"{BASE_URL}/api/admin/qris/text", headers=auth, json={"payload": bad})
    assert r.status_code == 400 and "Checksum" in r.json()["detail"]


def test_text_malformed_tlv(s, auth):
    r = s.post(f"{BASE_URL}/api/admin/qris/text", headers=auth, json={"payload": "000201010211XXabc"})
    assert r.status_code == 400, r.text


# --- Dynamic QRIS after upload ---
def test_dynamic_qris(s, auth):
    assert upload(s, auth, f"{T}/sample_qris_photo.jpg", "image/jpeg").status_code == 200
    r = s.post(f"{BASE_URL}/api/public/tips", json={"name": "TEST_qris", "amount": 15000, "message": "TEST_msg"})
    assert r.status_code == 200, r.text
    d = r.json()
    tid = d["tip"]["id"]
    try:
        img = Image.open(io.BytesIO(base64.b64decode(d["qr"].split(",", 1)[1])))
        dyn = zxingcpp.read_barcodes(img)[0].text
        tags = dict(qris.parse_tlv(dyn))
        assert tags["54"] == str(d["tip"]["total"])
        assert tags["01"] == "12"
        assert tags["59"] == "WARUNG KOPI SENJA"
        assert dyn[-4:] == qris.crc16(dyn[:-4])
        qris.validate(dyn)
        assert d["merchant"] == "WARUNG KOPI SENJA"
    finally:
        mc = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))
        mc[os.environ.get("DB_NAME", "test_database")].tips.delete_one({"id": tid})
