# Iteration 16: Konten (paid content) feature - admin CRUD, public listing, buy flow, tip isolation
import os
import time
from datetime import datetime, timedelta
from urllib.parse import urlparse, parse_qs

import pytest
import requests

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/")
TOKEN = open("/tmp/tok").read().strip().strip('"')
H = {"Authorization": f"Bearer {TOKEN}"}
CREATED = {"contents": [], "tips": []}


def _content(**kw):
    p = {"title": "TEST_Konten A", "caption": "cap", "description": "desc", "price": 25000,
         "drive_link": "https://drive.google.com/drive/folders/SECRET_TEST_DRIVE", "active": True, "thumbnail_id": ""}
    p.update(kw)
    return p


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for cid in CREATED["contents"]:
        requests.delete(f"{BASE_URL}/api/admin/contents/{cid}", headers=H)
    for tid in CREATED["tips"]:
        requests.delete(f"{BASE_URL}/api/admin/tips/{tid}", headers=H)


@pytest.fixture(scope="module")
def overlay_key():
    r = requests.get(f"{BASE_URL}/api/admin/links", headers=H)
    assert r.status_code == 200
    return parse_qs(urlparse(r.json()["alert_url"]).query)["key"][0]


# --- Admin CRUD ---
class TestAdminCrud:
    def test_401_without_token(self):
        assert requests.get(f"{BASE_URL}/api/admin/contents").status_code == 401
        assert requests.post(f"{BASE_URL}/api/admin/contents", json=_content()).status_code == 401
        assert requests.put(f"{BASE_URL}/api/admin/contents/x", json=_content()).status_code == 401
        assert requests.delete(f"{BASE_URL}/api/admin/contents/x").status_code == 401

    @pytest.mark.parametrize("bad", [{"title": ""}, {"price": 999}, {"drive_link": "drive.google.com/abc"},
                                     {"drive_link": "ftp://drive.google.com/x"}])
    def test_validation_422(self, bad):
        r = requests.post(f"{BASE_URL}/api/admin/contents", json=_content(**bad), headers=H)
        assert r.status_code == 422, r.text

    def test_bad_thumbnail_400(self):
        r = requests.post(f"{BASE_URL}/api/admin/contents", json=_content(thumbnail_id="nonexistent-id"), headers=H)
        assert r.status_code == 400

    def test_create_get_update_delete(self):
        r = requests.post(f"{BASE_URL}/api/admin/contents", json=_content(), headers=H)
        assert r.status_code == 200, r.text
        c = r.json()
        CREATED["contents"].append(c["id"])
        assert c["title"] == "TEST_Konten A" and c["price"] == 25000 and c["drive_link"].endswith("SECRET_TEST_DRIVE")
        lst = requests.get(f"{BASE_URL}/api/admin/contents", headers=H).json()
        assert any(x["id"] == c["id"] and x["drive_link"] for x in lst)
        r = requests.put(f"{BASE_URL}/api/admin/contents/{c['id']}", json=_content(title="TEST_Konten B", price=30000), headers=H)
        assert r.status_code == 200 and r.json()["title"] == "TEST_Konten B" and r.json()["id"] == c["id"]
        lst = requests.get(f"{BASE_URL}/api/admin/contents", headers=H).json()
        assert [x for x in lst if x["id"] == c["id"]][0]["price"] == 30000
        assert requests.put(f"{BASE_URL}/api/admin/contents/nope", json=_content(), headers=H).status_code == 404
        assert requests.delete(f"{BASE_URL}/api/admin/contents/{c['id']}", headers=H).status_code == 200
        CREATED["contents"].remove(c["id"])
        assert requests.delete(f"{BASE_URL}/api/admin/contents/{c['id']}", headers=H).status_code == 404


# --- Public listing / buy / flow ---
class TestPublic:
    @pytest.fixture(scope="class")
    def contents(self):
        a = requests.post(f"{BASE_URL}/api/admin/contents", json=_content(title="TEST_Active", price=15000), headers=H).json()
        b = requests.post(f"{BASE_URL}/api/admin/contents", json=_content(title="TEST_Inactive", active=False), headers=H).json()
        CREATED["contents"] += [a["id"], b["id"]]
        return a, b

    def test_public_list_fields(self, contents):
        a, b = contents
        r = requests.get(f"{BASE_URL}/api/public/contents")
        assert r.status_code == 200
        d = r.json()
        assert "SECRET_TEST_DRIVE" not in r.text and "drive" not in r.text.lower()
        ids = [c["id"] for c in d["contents"]]
        assert a["id"] in ids and b["id"] not in ids
        for c in d["contents"]:
            assert set(c.keys()) == {"id", "thumbnail_id", "title", "caption", "description", "price"}

    def test_konten_page_html(self):
        r = requests.get(f"{BASE_URL}/api/konten")
        assert r.status_code == 200 and "text/html" in r.headers["content-type"]
        assert "SECRET_TEST_DRIVE" not in r.text and "drive_link" not in r.text

    @pytest.mark.parametrize("email", ["bad", "a@b", "no space@x.com", ""])
    def test_buy_invalid_email(self, contents, email):
        r = requests.post(f"{BASE_URL}/api/public/contents/{contents[0]['id']}/buy", json={"name": "TEST_B", "email": email})
        assert r.status_code in (400, 422)

    def test_buy_inactive_unknown_404(self, contents):
        body = {"name": "TEST_B", "email": "x@gmail.com"}
        assert requests.post(f"{BASE_URL}/api/public/contents/{contents[1]['id']}/buy", json=body).status_code == 404
        assert requests.post(f"{BASE_URL}/api/public/contents/unknown/buy", json=body).status_code == 404

    def test_buy_full_flow(self, contents, overlay_key):
        a = contents[0]
        goal_before = requests.get(f"{BASE_URL}/api/overlay/data/goal", params={"key": overlay_key}).json()["current"]
        after = (datetime.utcnow() - timedelta(seconds=5)).isoformat()
        r1 = requests.post(f"{BASE_URL}/api/public/contents/{a['id']}/buy", json={"name": "TEST_Buyer", "email": "TEST.Buyer@Gmail.COM"})
        assert r1.status_code == 200, r1.text
        assert "SECRET_TEST_DRIVE" not in r1.text and "drive_link" not in r1.text
        d = r1.json(); t = d["tip"]; CREATED["tips"].append(t["id"])
        assert t["kind"] == "content" and t["content_id"] == a["id"] and t["content_title"] == "TEST_Active"
        assert t["email"] == "test.buyer@gmail.com" and t["amount"] == 15000 and t["status"] == "waiting"
        assert t["total"] == 15000 + t["unique_code"] and t["unique_code"] > 0
        assert d["qr"].startswith("data:image/")
        exp = datetime.fromisoformat(d["expires_at"].replace("Z", "+00:00"))
        cr = datetime.fromisoformat(t["created_at"].replace("Z", "+00:00"))
        assert abs((exp - cr).total_seconds() - 3600) < 2
        # sequential code
        r2 = requests.post(f"{BASE_URL}/api/public/contents/{a['id']}/buy", json={"name": "TEST_Buyer2", "email": "b2@gmail.com"})
        t2 = r2.json()["tip"]; CREATED["tips"].append(t2["id"])
        assert t2["unique_code"] != t["unique_code"]
        # paid -> pending
        p = requests.post(f"{BASE_URL}/api/public/tips/{t['id']}/paid").json()
        assert p["status"] == "pending"
        pend = requests.get(f"{BASE_URL}/api/admin/tips", params={"status": "pending"}, headers=H).json()
        m = [x for x in pend if x["id"] == t["id"]]
        assert m and m[0]["kind"] == "content" and m[0]["content_title"] == "TEST_Active" and m[0]["email"] == "test.buyer@gmail.com"
        # approve
        ap = requests.post(f"{BASE_URL}/api/admin/tips/{t['id']}/approve", headers=H)
        assert ap.status_code == 200
        assert requests.get(f"{BASE_URL}/api/public/tips/{t['id']}").json() == {"status": "approved"}
        # isolation from overlay
        al = requests.get(f"{BASE_URL}/api/overlay/data/alerts", params={"key": overlay_key, "after": after}).json()
        assert t["id"] not in [x["id"] for x in al["alerts"]]
        goal_after = requests.get(f"{BASE_URL}/api/overlay/data/goal", params={"key": overlay_key}).json()["current"]
        assert goal_after == goal_before

    def test_normal_tip_still_works(self, overlay_key):
        after = (datetime.utcnow() - timedelta(seconds=5)).isoformat()
        goal_before = requests.get(f"{BASE_URL}/api/overlay/data/goal", params={"key": overlay_key}).json()["current"]
        r = requests.post(f"{BASE_URL}/api/public/tips", json={"name": "TEST_Tipper", "amount": 5000, "message": "hi"})
        assert r.status_code == 200, r.text
        t = r.json()["tip"]; CREATED["tips"].append(t["id"])
        assert t["kind"] == "tip" and t["email"] == "" and t["content_id"] == ""
        assert requests.post(f"{BASE_URL}/api/public/tips/{t['id']}/paid").json()["status"] == "pending"
        assert requests.post(f"{BASE_URL}/api/admin/tips/{t['id']}/approve", headers=H).status_code == 200
        time.sleep(0.5)
        goal_after = requests.get(f"{BASE_URL}/api/overlay/data/goal", params={"key": overlay_key}).json()["current"]
        assert goal_after == goal_before + 5000
        al = requests.get(f"{BASE_URL}/api/overlay/data/alerts", params={"key": overlay_key, "after": after}).json()
        min_amt = al["config"].get("min_amount", 0)
        if 5000 >= min_amt:
            assert t["id"] in [x["id"] for x in al["alerts"]]
