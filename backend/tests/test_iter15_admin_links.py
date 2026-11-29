# Iteration 15: GET /api/admin/links (server-built public links) + public endpoints work without auth + prod read-only smoke
import uuid

import pytest
import requests
from dotenv import dotenv_values

FE = dotenv_values("/app/frontend/.env")
import os
BASE_URL = (os.environ.get("EXPO_BACKEND_URL") or FE.get("EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
PROD = "https://tipstream-1.emergent.host"
TOKEN = open("/tmp/tok").read().strip().strip('"')
CREATED: list[str] = []


@pytest.fixture(scope="module")
def admin():
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {TOKEN}"})
    yield s
    for tid in CREATED:  # cleanup only tips we created
        s.delete(f"{BASE_URL}/api/admin/tips/{tid}")


@pytest.fixture(scope="module")
def settings(admin):
    r = admin.get(f"{BASE_URL}/api/admin/settings")
    assert r.status_code == 200
    return r.json()


# --- admin links ---
class TestAdminLinks:
    def test_links_shape_and_values(self, admin, settings):
        r = admin.get(f"{BASE_URL}/api/admin/links")
        assert r.status_code == 200
        d = r.json()
        assert set(d) >= {"base", "tip_url", "alert_url", "goal_url", "qr_url", "is_preview"}
        assert d["base"] == BASE_URL
        assert d["base"].startswith("https://")
        k = settings["overlay_key"]
        assert d["tip_url"] == f"{BASE_URL}/api/tip"
        assert d["alert_url"] == f"{BASE_URL}/api/overlay/alert?key={k}"
        assert d["goal_url"] == f"{BASE_URL}/api/overlay/goal?key={k}"
        assert d["qr_url"] == f"{BASE_URL}/api/overlay/qr?key={k}"
        assert d["is_preview"] is True

    def test_links_no_token_401(self):
        assert requests.get(f"{BASE_URL}/api/admin/links").status_code == 401

    def test_links_bad_token_401(self):
        r = requests.get(f"{BASE_URL}/api/admin/links", headers={"Authorization": "Bearer abc"})
        assert r.status_code == 401

    def test_links_urls_reachable(self, admin):
        d = admin.get(f"{BASE_URL}/api/admin/links").json()
        for u in (d["tip_url"], d["alert_url"], d["goal_url"], d["qr_url"]):
            r = requests.get(u)
            assert r.status_code == 200, u
            assert "text/html" in r.headers.get("content-type", ""), u


# --- public endpoints without any auth ---
class TestPublicNoAuth:
    def test_tip_page(self):
        r = requests.get(f"{BASE_URL}/api/tip")
        assert r.status_code == 200
        assert "text/html" in r.headers["content-type"]
        assert "<html" in r.text.lower()

    def test_public_profile(self):
        r = requests.get(f"{BASE_URL}/api/public/profile")
        assert r.status_code == 200
        d = r.json()
        assert "creator_name" in d and "min_amount" in d
        assert "pin_hash" not in d and "overlay_key" not in d

    def test_create_tip_no_auth(self, admin):
        mn = max(int(requests.get(f"{BASE_URL}/api/public/profile").json().get("min_amount", 1000)), 1000)
        r = requests.post(f"{BASE_URL}/api/public/tips",
                          json={"name": f"TEST_L_{uuid.uuid4().hex[:6]}", "amount": mn, "message": "TEST_ links"})
        assert r.status_code == 200, r.text
        d = r.json()
        tid = d["tip"]["id"]
        CREATED.append(tid)
        assert d["qr"].startswith("data:image")
        g = requests.get(f"{BASE_URL}/api/public/tips/{tid}")
        assert g.status_code == 200
        assert g.json()["status"] == "waiting"
        p = requests.post(f"{BASE_URL}/api/public/tips/{tid}/paid")
        assert p.status_code == 200 and p.json()["status"] == "pending"


# --- production READ-ONLY smoke ---
class TestProdReadOnly:
    def test_prod_tip_page(self):
        r = requests.get(f"{PROD}/api/tip", timeout=20)
        assert r.status_code == 200
        assert "text/html" in r.headers["content-type"]

    def test_prod_profile(self):
        r = requests.get(f"{PROD}/api/public/profile", timeout=20)
        assert r.status_code == 200
        assert "creator_name" in r.json()
