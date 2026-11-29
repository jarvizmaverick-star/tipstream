# QRIS follow-up fixes (iteration 5): empty file, transparent PNG, threadpool decode, 15MB limit, regression
import os
import sys
import threading
import time
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
import zxingcpp
from dotenv import dotenv_values
from PIL import Image

sys.path.insert(0, "/app/backend")
import qris  # noqa: E402

BASE_URL = os.environ.get("EXPO_BACKEND_URL").rstrip("/")
T = "/app/tests"
SECRET = dotenv_values("/app/backend/.env")["JWT_SECRET"]
PHOTO_PAYLOAD = open(f"{T}/sample_qris_photo_payload.txt").read().strip()
SAMPLE_PAYLOAD = zxingcpp.read_barcodes(Image.open(f"{T}/sample_qris.png"))[0].text.strip()


def make_token():
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": "admin", "iat": now, "exp": now + timedelta(hours=1)}, SECRET, algorithm="HS256")


@pytest.fixture(scope="module")
def s():
    return requests.Session()


@pytest.fixture(scope="module")
def auth():
    return {"Authorization": f"Bearer {make_token()}"}


@pytest.fixture(scope="module", autouse=True)
def restore(s, auth):
    before = s.get(f"{BASE_URL}/api/admin/settings", headers=auth).json()
    yield
    with open(f"{T}/sample_qris.png", "rb") as f:
        r = s.post(f"{BASE_URL}/api/admin/qris", headers=auth, files={"image": ("q.png", f, "image/png")})
    assert r.status_code == 200 and r.json()["qris_merchant"] == "TIPSTREAM TEST"
    after = s.get(f"{BASE_URL}/api/admin/settings", headers=auth).json()
    assert after["creator_name"] == before["creator_name"]


def upload(s, auth, name, data, mime):
    return s.post(f"{BASE_URL}/api/admin/qris", headers=auth, files={"image": (name, data, mime)}, timeout=120)


# --- Fix 1: empty file -> 400 ---
def test_empty_file_400(s, auth):
    r = upload(s, auth, "empty.png", b"", "image/png")
    assert r.status_code == 400, r.text
    assert "File gambar kosong" in r.json()["detail"]


# --- Fix 2: transparent PNG composited on white ---
def test_transparent_png(s, auth):
    img = Image.open(f"{T}/sample_qris_transparent.png")
    print("transparent mode:", img.mode)
    with open(f"{T}/sample_qris_transparent.png", "rb") as f:
        r = upload(s, auth, "t.png", f.read(), "image/png")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["qris_merchant"] == "TIPSTREAM TEST"
    assert d["qris_payload"].startswith("000201")


# --- Fix 3a: decode runs in threadpool (event loop not blocked) ---
def test_concurrent_profile_fast_during_large_upload(auth):
    data = open(f"{T}/sample_qris_large.jpg", "rb").read()
    res = {}

    def do_upload():
        t0 = time.time()
        r = requests.post(f"{BASE_URL}/api/admin/qris", headers=auth,
                          files={"image": ("l.jpg", data, "image/jpeg")}, timeout=120)
        res["upload"] = (r.status_code, time.time() - t0)

    th = threading.Thread(target=do_upload)
    th.start()
    time.sleep(0.3)
    lat = []
    while th.is_alive() and len(lat) < 20:
        t0 = time.time()
        r = requests.get(f"{BASE_URL}/api/public/profile", timeout=30)
        assert r.status_code == 200
        lat.append(time.time() - t0)
        time.sleep(0.05)
    th.join()
    print("upload:", res["upload"], "profile latencies:", [round(x, 2) for x in lat])
    assert res["upload"][0] == 200
    if lat:
        assert max(lat) < 2.0, lat


# --- Fix 3b: >15MB -> 400 ---
def test_over_15mb_400(s, auth):
    data = open(f"{T}/sample_qris.png", "rb").read()
    data = data + b"\0" * (15 * 1024 * 1024 + 10 - len(data))
    r = upload(s, auth, "big.png", data, "image/png")
    assert r.status_code == 400, r.text[:300]
    assert "Ukuran gambar maksimal 15 MB" in r.json()["detail"]


# --- Regression: known images decode exact payload ---
@pytest.mark.parametrize("fname,mime,merchant,expected", [
    ("sample_qris_photo.jpg", "image/jpeg", "WARUNG KOPI SENJA", PHOTO_PAYLOAD),
    ("sample_qris_photo.heic", "image/heic", "WARUNG KOPI SENJA", PHOTO_PAYLOAD),
    ("sample_qris_inverted.png", "image/png", None, None),
    ("sample_qris.png", "image/png", "TIPSTREAM TEST", SAMPLE_PAYLOAD),
])
def test_regression_uploads(s, auth, fname, mime, merchant, expected):
    with open(f"{T}/{fname}", "rb") as f:
        r = upload(s, auth, fname, f.read(), mime)
    assert r.status_code == 200, r.text
    d = r.json()
    qris.validate(d["qris_payload"])
    if merchant:
        assert d["qris_merchant"] == merchant
    if expected:
        assert d["qris_payload"] == expected
    g = s.get(f"{BASE_URL}/api/admin/settings", headers=auth).json()
    assert g["qris_payload"] == d["qris_payload"]


def test_manual_text_ok_and_invalid(s, auth):
    r = s.post(f"{BASE_URL}/api/admin/qris/text", headers=auth, json={"payload": PHOTO_PAYLOAD + "\n"})
    assert r.status_code == 200, r.text
    assert r.json()["qris_merchant"] == "WARUNG KOPI SENJA"
    r = s.post(f"{BASE_URL}/api/admin/qris/text", headers=auth, json={"payload": "hello"})
    assert r.status_code == 400


def test_garbage_bytes_400(s, auth):
    r = upload(s, auth, "x.png", b"not an image at all", "image/png")
    assert r.status_code == 400
    assert "Format gambar" in r.json()["detail"]


def test_no_auth_401(s):
    r = s.post(f"{BASE_URL}/api/admin/qris", files={"image": ("q.png", b"x", "image/png")})
    assert r.status_code in (401, 403)
