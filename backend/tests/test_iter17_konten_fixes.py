# Iteration 17: Konten fixes retest - media delete clears contents.thumbnail_id, buy email trimming/lowercasing
import os
import sys

import pytest
import requests

sys.path.insert(0, os.path.dirname(__file__))
from test_iter10_native_multipart import BASE_URL, H, GIF, build_multipart  # noqa: E402

CREATED = {"contents": [], "tips": [], "media": []}


def _content(**kw):
    p = {"title": "TEST_i17 Konten", "caption": "cap", "description": "desc", "price": 15000,
         "drive_link": "https://drive.google.com/drive/folders/TEST_I17", "active": True, "thumbnail_id": ""}
    p.update(kw)
    return p


def upload_gif(name="TEST_i17_thumb.gif"):
    body, b = build_multipart("file", name, "image/gif", GIF)
    r = requests.post(f"{BASE_URL}/api/admin/media", data=body, timeout=60,
                      headers={**H, "Content-Type": f"multipart/form-data; boundary={b}"})
    assert r.status_code == 200, r.text
    mid = r.json()["id"]
    CREATED["media"].append(mid)
    return mid


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for cid in CREATED["contents"]:
        requests.delete(f"{BASE_URL}/api/admin/contents/{cid}", headers=H, timeout=30)
    for tid in CREATED["tips"]:
        requests.delete(f"{BASE_URL}/api/admin/tips/{tid}", headers=H, timeout=30)
    for mid in CREATED["media"]:
        requests.delete(f"{BASE_URL}/api/admin/media/{mid}", headers=H, timeout=30)


# --- Media delete clears content thumbnail ---
class TestThumbCleanup:
    def test_delete_media_clears_thumbnail(self):
        mid = upload_gif()
        r = requests.post(f"{BASE_URL}/api/admin/contents", json=_content(thumbnail_id=mid), headers=H)
        assert r.status_code == 200, r.text
        c = r.json()
        CREATED["contents"].append(c["id"])
        assert c["thumbnail_id"] == mid
        pub = requests.get(f"{BASE_URL}/api/public/contents").json()["contents"]
        assert next(x for x in pub if x["id"] == c["id"])["thumbnail_id"] == mid

        d = requests.delete(f"{BASE_URL}/api/admin/media/{mid}", headers=H)
        assert d.status_code == 200
        adm = requests.get(f"{BASE_URL}/api/admin/contents", headers=H).json()
        assert next(x for x in adm if x["id"] == c["id"])["thumbnail_id"] == ""
        pub = requests.get(f"{BASE_URL}/api/public/contents").json()["contents"]
        assert next(x for x in pub if x["id"] == c["id"])["thumbnail_id"] == ""
        assert requests.get(f"{BASE_URL}/api/media/{mid}").status_code == 404

        # Saving the content now succeeds (previously 400 'Thumbnail tidak ditemukan')
        u = requests.put(f"{BASE_URL}/api/admin/contents/{c['id']}",
                         json=_content(title="TEST_i17 Edited", thumbnail_id=""), headers=H)
        assert u.status_code == 200, u.text
        assert u.json()["title"] == "TEST_i17 Edited" and u.json()["thumbnail_id"] == ""

    def test_put_with_deleted_thumb_still_400(self):
        mid = upload_gif("TEST_i17_thumb2.gif")
        r = requests.post(f"{BASE_URL}/api/admin/contents", json=_content(thumbnail_id=mid), headers=H)
        cid = r.json()["id"]
        CREATED["contents"].append(cid)
        requests.delete(f"{BASE_URL}/api/admin/media/{mid}", headers=H)
        u = requests.put(f"{BASE_URL}/api/admin/contents/{cid}", json=_content(thumbnail_id=mid), headers=H)
        assert u.status_code == 400


# --- Buy email trim/lowercase ---
class TestBuyEmail:
    @pytest.fixture(scope="class")
    def cid(self):
        r = requests.post(f"{BASE_URL}/api/admin/contents", json=_content(title="TEST_i17 Buy"), headers=H)
        assert r.status_code == 200
        CREATED["contents"].append(r.json()["id"])
        return r.json()["id"]

    @pytest.mark.parametrize("raw", ["  TEST_Buyer@Example.COM  ", "\tTEST_buyer@example.com\n", "TEST_buyer@example.com "])
    def test_spaces_trimmed(self, cid, raw):
        r = requests.post(f"{BASE_URL}/api/public/contents/{cid}/buy", json={"name": "TEST_i17", "email": raw})
        assert r.status_code == 200, r.text
        t = r.json()["tip"]
        CREATED["tips"].append(t["id"])
        assert t["email"] == "test_buyer@example.com"
        assert t["kind"] == "content" and t["amount"] == 15000

    @pytest.mark.parametrize("bad", ["   ", "no at.com", "a b@c.com", " @x.com ", "abc"])
    def test_invalid_email_422(self, cid, bad):
        r = requests.post(f"{BASE_URL}/api/public/contents/{cid}/buy", json={"name": "TEST_i17", "email": bad})
        assert r.status_code == 422, r.text
