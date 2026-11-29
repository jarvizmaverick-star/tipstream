# Iteration 11: media delete idempotency (404 on already-deleted), native multipart regression GIF+WAV, CRLF filename sanitising
import os
import sys

import pytest
import requests

sys.path.insert(0, os.path.dirname(__file__))
from test_iter10_native_multipart import BASE_URL, H, GIF, WAV, build_multipart  # noqa: E402

CREATED = []


def upload(fname, ctype, data):
    body, b = build_multipart("file", fname, ctype, data)
    return requests.post(f"{BASE_URL}/api/admin/media", data=body, timeout=60,
                         headers={**H, "Content-Type": f"multipart/form-data; boundary={b}"})


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for mid in CREATED:
        requests.delete(f"{BASE_URL}/api/admin/media/{mid}", headers=H, timeout=30)


class TestRegressionUpload:
    @pytest.mark.parametrize("fname,ctype,data,kind", [
        ("TEST_i11.gif", "image/gif", GIF, "image"),
        ("TEST_i11.wav", "audio/wav", WAV, "audio"),
    ])
    def test_upload_identical_bytes(self, fname, ctype, data, kind):
        r = upload(fname, ctype, data)
        assert r.status_code == 200, r.text
        m = r.json()
        CREATED.append(m["id"])
        assert m["kind"] == kind
        assert m["name"] == fname
        g = requests.get(f"{BASE_URL}/api/media/{m['id']}", timeout=30)
        assert g.status_code == 200
        assert g.content == data
        lst = requests.get(f"{BASE_URL}/api/admin/media?kind={kind}", headers=H, timeout=30).json()
        assert any(x["id"] == m["id"] for x in lst)


class TestCRLFFilename:
    def test_crlf_stripped_name_uploads(self):
        # Simulate upload.ts sanitising: replace(/["\r\n]/g, "")
        raw = 'TEST_evil\r\nContent-Type: text/html\r\n"x.gif'
        clean = raw.replace('"', "").replace("\r", "").replace("\n", "")
        r = upload(clean, "image/gif", GIF)
        assert r.status_code == 200, r.text
        m = r.json()
        CREATED.append(m["id"])
        assert "\r" not in m["name"] and "\n" not in m["name"]
        assert requests.get(f"{BASE_URL}/api/media/{m['id']}", timeout=30).content == GIF


class TestDelete:
    def test_delete_then_404(self):
        r = upload("TEST_i11_del.gif", "image/gif", GIF)
        assert r.status_code == 200
        mid = r.json()["id"]
        d1 = requests.delete(f"{BASE_URL}/api/admin/media/{mid}", headers=H, timeout=30)
        assert d1.status_code == 200 and d1.json().get("ok") is True
        d2 = requests.delete(f"{BASE_URL}/api/admin/media/{mid}", headers=H, timeout=30)
        assert d2.status_code == 404
        assert isinstance(d2.json().get("detail"), str)
        assert requests.get(f"{BASE_URL}/api/media/{mid}", timeout=30).status_code == 404
        lst = requests.get(f"{BASE_URL}/api/admin/media?kind=image", headers=H, timeout=30).json()
        assert not any(x["id"] == mid for x in lst)

    def test_delete_nonexistent_404(self):
        r = requests.delete(f"{BASE_URL}/api/admin/media/does-not-exist-xyz", headers=H, timeout=30)
        assert r.status_code == 404

    def test_delete_requires_auth(self):
        r = requests.delete(f"{BASE_URL}/api/admin/media/does-not-exist-xyz", timeout=30)
        assert r.status_code in (401, 403)
