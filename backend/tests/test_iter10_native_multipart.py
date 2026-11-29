# Iteration 10: native upload path emulation — hand-built multipart body identical to frontend/src/utils/upload.ts
# (boundary '----tipstream<hex>', CRLF framing, closing boundary) for /api/admin/media + /api/admin/qris, HEIC->JPEG, rejects.
import os
import io
import time
import random
import struct
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests

BASE_URL = (os.environ.get("EXPO_BACKEND_URL") or os.environ.get("EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
ENV = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
CREATED = []

# Real-ish payloads; include random binary tail with CRLF / '--' sequences to stress the framing
NOISE = bytes(random.Random(7).getrandbits(8) for _ in range(4000)) + b"\r\n--\r\n\r\n------tipstream\r\n"
GIF = b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;" + NOISE
PNG = open("/app/tests/sample_qris.png", "rb").read()
JPG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + NOISE + b"\xff\xd9"
WAV = b"RIFF" + struct.pack("<I", 36 + len(NOISE)) + b"WAVEfmt " + b"\x10\x00\x00\x00\x01\x00\x01\x00\x40\x1f\x00\x00\x80\x3e\x00\x00\x02\x00\x10\x00data" + struct.pack("<I", len(NOISE)) + NOISE
MP3 = b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x00" + NOISE
OGG = b"OggS\x00\x02" + NOISE
M4A = b"\x00\x00\x00\x20ftypM4A " + NOISE


def _token():
    t = datetime.now(timezone.utc)
    return jwt.encode({"sub": "admin", "iat": t, "exp": t + timedelta(hours=2)}, ENV["JWT_SECRET"].strip('"'), algorithm="HS256")


H = {"Authorization": f"Bearer {_token()}"}


def build_multipart(field, filename, ctype, data, fields=None):
    """Byte-identical port of nativeMultipart() in upload.ts"""
    boundary = "----tipstream" + format(random.getrandbits(52), "x") + format(int(time.time() * 1000), "x")
    chunks = []
    for k, v in (fields or {}).items():
        chunks.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    name = filename.replace('"', "")
    chunks.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{name}"\r\nContent-Type: {ctype or "application/octet-stream"}\r\n\r\n'.encode())
    chunks.append(data)
    chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode())
    return b"".join(chunks), boundary


def post_native(path, field, filename, ctype, data):
    body, b = build_multipart(field, filename, ctype, data)
    return requests.post(f"{BASE_URL}{path}", data=body, timeout=60,
                         headers={**H, "Content-Type": f"multipart/form-data; boundary={b}"})


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for mid in CREATED:
        requests.delete(f"{BASE_URL}/api/admin/media/{mid}", headers=H, timeout=30)


CASES = [
    ("1000326529.gif", "image/gif", GIF, "image", "image/gif"),
    ("1000326529.png", "image/png", PNG, "image", "image/png"),
    ("IMG_20261129.jpg", "image/jpeg", JPG, "image", "image/jpeg"),
    ("coin.wav", "audio/wav", WAV, "audio", "audio/wav"),
    ("sfx.mp3", "audio/mpeg", MP3, "audio", "audio/mpeg"),
    ("sfx.ogg", "audio/ogg", OGG, "audio", "audio/ogg"),
    ("rekaman.m4a", "audio/mp4", M4A, "audio", "audio/mp4"),
]


class TestNativeMultipartMedia:
    @pytest.mark.parametrize("fname,ctype,data,kind,exp_ct", CASES)
    def test_upload_roundtrip_bytes(self, fname, ctype, data, kind, exp_ct):
        r = post_native("/api/admin/media", "file", "TEST_" + fname, ctype, data)
        assert r.status_code == 200, r.text
        m = r.json()
        CREATED.append(m["id"])
        assert m["kind"] == kind and m["content_type"] == exp_ct
        assert m["size"] == len(data), f"size mismatch {m['size']} != {len(data)}"
        assert m["name"] == "TEST_" + fname
        g = requests.get(f"{BASE_URL}/api/media/{m['id']}", timeout=30)
        assert g.status_code == 200 and g.headers["content-type"].startswith(exp_ct)
        assert g.content == data, "served bytes differ from uploaded bytes"
        lst = requests.get(f"{BASE_URL}/api/admin/media", params={"kind": kind}, headers=H, timeout=30).json()
        assert any(x["id"] == m["id"] for x in lst)

    def test_octet_stream_type_sniffed(self):
        # mimeType missing on device -> upload.ts sends application/octet-stream; server must sniff
        r = post_native("/api/admin/media", "file", "TEST_noext", None, GIF)
        assert r.status_code == 200, r.text
        CREATED.append(r.json()["id"])
        assert r.json()["content_type"] == "image/gif"

    def test_unicode_filename(self):
        r = post_native("/api/admin/media", "file", "TEST_suara_ñ_🎵.mp3", "audio/mpeg", MP3)
        assert r.status_code == 200, r.text
        CREATED.append(r.json()["id"])
        assert r.json()["name"] == "TEST_suara_ñ_🎵.mp3"

    @pytest.mark.parametrize("fname", ["/app/tests/sample_qris_photo.heic", "GEN_HEIC", "GEN_MIF1"])
    def test_heic_converted_to_jpeg(self, fname):
        if fname.startswith("GEN"):
            import pillow_heif
            from PIL import Image
            pillow_heif.register_heif_opener()
            buf = io.BytesIO()
            Image.new("RGB", (64, 48), (200, 30, 90)).save(buf, "HEIF")
            data = buf.getvalue()
            if fname == "GEN_MIF1":
                data = data[:8] + b"mif1" + data[12:]
        else:
            data = open(fname, "rb").read()
        assert data[4:8] == b"ftyp"
        r = post_native("/api/admin/media", "file", "TEST_IMG_0001.HEIC", "image/heic", data)
        assert r.status_code == 200, r.text
        m = r.json()
        CREATED.append(m["id"])
        assert m["kind"] == "image" and m["content_type"] == "image/jpeg"
        g = requests.get(f"{BASE_URL}/api/media/{m['id']}", timeout=30)
        assert g.status_code == 200 and g.headers["content-type"].startswith("image/jpeg")
        assert g.content[:3] == b"\xff\xd8\xff"

    @pytest.mark.parametrize("fname,ctype,data", [
        ("TEST_x.txt", "text/plain", b"hello world this is text"),
        ("TEST_x.html", "text/html", b"<html><body>hi</body></html>"),
        ("TEST_empty.png", "image/png", b""),
        ("TEST_14b.png", "image/png", b"\x00" * 14),
    ])
    def test_rejects_bad(self, fname, ctype, data):
        r = post_native("/api/admin/media", "file", fname, ctype, data)
        assert r.status_code == 400, r.text
        assert isinstance(r.json().get("detail"), str)

    def test_requires_auth(self):
        body, b = build_multipart("file", "TEST_a.gif", "image/gif", GIF)
        r = requests.post(f"{BASE_URL}/api/admin/media", data=body, headers={"Content-Type": f"multipart/form-data; boundary={b}"}, timeout=30)
        assert r.status_code in (401, 403)

    def test_delete_then_404(self):
        r = post_native("/api/admin/media", "file", "TEST_del.gif", "image/gif", GIF)
        mid = r.json()["id"]
        d = requests.delete(f"{BASE_URL}/api/admin/media/{mid}", headers=H, timeout=30)
        assert d.status_code == 200
        assert requests.get(f"{BASE_URL}/api/media/{mid}", timeout=30).status_code == 404


class TestNativeMultipartQris:
    def test_qris_native_format_same_payload(self):
        before = requests.get(f"{BASE_URL}/api/admin/settings", headers=H, timeout=30).json()
        orig = before.get("qris_payload")
        try:
            r = post_native("/api/admin/qris", "image", "qris.jpg", "image/png", PNG)
            assert r.status_code == 200, r.text
            assert r.json()["qris_merchant"]
            assert r.json()["qris_payload"] == orig, "sample_qris.png decoded to a different payload"
        finally:
            after = requests.get(f"{BASE_URL}/api/admin/settings", headers=H, timeout=30).json()
            if orig and after.get("qris_payload") != orig:
                requests.post(f"{BASE_URL}/api/admin/qris/text", json={"payload": orig}, headers=H, timeout=30)

    def test_qris_native_bad_image_400(self):
        r = post_native("/api/admin/qris", "image", "qris.gif", "image/gif", GIF)
        assert r.status_code == 400
