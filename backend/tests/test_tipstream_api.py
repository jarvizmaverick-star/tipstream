# TipStream backend regression tests: auth, QRIS, public tips, admin inbox, overlay
import os
import time
from datetime import datetime, timezone, timedelta
import pytest
import requests

BASE_URL = os.environ.get("EXPO_BACKEND_URL").rstrip("/")
PIN = "123456"
SAMPLE_QRIS = "/app/tests/sample_qris.png"


@pytest.fixture(scope="module")
def s():
    return requests.Session()


@pytest.fixture(scope="module")
def auth(s):
    r = s.post(f"{BASE_URL}/api/auth/login", json={"pin": PIN})
    if r.status_code != 200:
        pytest.skip("login failed")
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="module")
def settings(s, auth):
    return s.get(f"{BASE_URL}/api/admin/settings", headers=auth).json()


# --- Auth ---
class TestAuth:
    def test_login_ok(self, s):
        r = s.post(f"{BASE_URL}/api/auth/login", json={"pin": PIN})
        assert r.status_code == 200 and r.json()["access_token"]

    def test_login_wrong(self, s):
        r = s.post(f"{BASE_URL}/api/auth/login", json={"pin": "000000"})
        assert r.status_code == 401

    def test_login_bad_format(self, s):
        assert s.post(f"{BASE_URL}/api/auth/login", json={"pin": "12"}).status_code == 422

    def test_admin_requires_token(self, s):
        assert s.get(f"{BASE_URL}/api/admin/settings").status_code == 401
        assert s.get(f"{BASE_URL}/api/admin/settings", headers={"Authorization": "Bearer junk"}).status_code == 401

    def test_change_pin_and_restore(self, s, auth):
        r = s.post(f"{BASE_URL}/api/auth/change-pin", headers=auth, json={"current_pin": "999999", "new_pin": "654321"})
        assert r.status_code == 401
        r = s.post(f"{BASE_URL}/api/auth/change-pin", headers=auth, json={"current_pin": PIN, "new_pin": "654321"})
        assert r.status_code == 200
        try:
            assert s.post(f"{BASE_URL}/api/auth/login", json={"pin": "654321"}).status_code == 200
            assert s.post(f"{BASE_URL}/api/auth/login", json={"pin": PIN}).status_code == 401
        finally:
            r = s.post(f"{BASE_URL}/api/auth/change-pin", headers=auth, json={"current_pin": "654321", "new_pin": PIN})
            assert r.status_code == 200
        assert s.post(f"{BASE_URL}/api/auth/login", json={"pin": PIN}).status_code == 200


# --- QRIS upload ---
class TestQris:
    def test_upload_sample(self, s, auth):
        with open(SAMPLE_QRIS, "rb") as f:
            r = s.post(f"{BASE_URL}/api/admin/qris", headers=auth, files={"image": ("q.png", f, "image/png")})
        assert r.status_code == 200, r.text
        assert r.json()["qris_merchant"] == "TIPSTREAM TEST"
        assert r.json()["qris_payload"].startswith("000201")

    def test_upload_invalid(self, s, auth):
        r = s.post(f"{BASE_URL}/api/admin/qris", headers=auth, files={"image": ("x.png", b"notanimage", "image/png")})
        assert r.status_code == 400

    def test_upload_non_qris_qr(self, s, auth):
        png = s.get(f"{BASE_URL}/api/qr", params={"data": "hello world"}).content
        r = s.post(f"{BASE_URL}/api/admin/qris", headers=auth, files={"image": ("x.png", png, "image/png")})
        assert r.status_code == 400

    def test_qris_text_invalid(self, s, auth):
        r = s.post(f"{BASE_URL}/api/admin/qris/text", headers=auth, json={"payload": "garbage"})
        assert r.status_code == 400


# --- Public tips + admin decisions + overlay ---
class TestTipFlow:
    created = []

    def test_profile(self, s):
        r = s.get(f"{BASE_URL}/api/public/profile")
        d = r.json()
        assert r.status_code == 200 and d["qris_ready"] is True and isinstance(d["presets"], list)
        assert "qris_payload" not in d

    def test_min_amount(self, s):
        assert s.post(f"{BASE_URL}/api/public/tips", json={"name": "TEST_x", "amount": 500}).status_code in (400, 422)
        assert s.post(f"{BASE_URL}/api/public/tips", json={"name": "", "amount": 5000}).status_code == 422

    def _create(self, s, amount=10000, name="TEST_viewer"):
        r = s.post(f"{BASE_URL}/api/public/tips", json={"name": name, "amount": amount, "message": "TEST_msg"})
        assert r.status_code == 200, r.text
        d = r.json()
        t = d["tip"]
        assert 1 <= t["unique_code"] <= 299 and t["total"] == amount + t["unique_code"]
        assert d["qr"].startswith("data:image/png;base64,")
        assert t["status"] == "waiting"
        TestTipFlow.created.append(t["id"])
        return t

    def test_full_approve_flow(self, s, auth, settings):
        key = settings["overlay_key"]
        before = s.get(f"{BASE_URL}/api/admin/stats", headers=auth).json()
        cursor = datetime.now(timezone.utc).isoformat()
        t = self._create(s, 12000)
        r = s.post(f"{BASE_URL}/api/public/tips/{t['id']}/paid")
        assert r.json() == {"status": "pending", "updated": True}
        assert s.post(f"{BASE_URL}/api/public/tips/{t['id']}/paid").json()["updated"] is False
        assert s.get(f"{BASE_URL}/api/public/tips/{t['id']}").json()["status"] == "pending"
        pend = s.get(f"{BASE_URL}/api/admin/tips?status=pending", headers=auth).json()
        assert any(x["id"] == t["id"] for x in pend)
        r = s.post(f"{BASE_URL}/api/admin/tips/{t['id']}/approve", headers=auth)
        assert r.status_code == 200 and r.json()["status"] == "approved"
        assert s.post(f"{BASE_URL}/api/admin/tips/{t['id']}/approve", headers=auth).status_code == 400
        assert s.get(f"{BASE_URL}/api/public/tips/{t['id']}").json()["status"] == "approved"
        appr = s.get(f"{BASE_URL}/api/admin/tips?status=approved", headers=auth).json()
        assert any(x["id"] == t["id"] for x in appr)
        after = s.get(f"{BASE_URL}/api/admin/stats", headers=auth).json()
        assert after["goal_current"] == before["goal_current"] + 12000
        assert after["today_total"] == before["today_total"] + 12000
        al = s.get(f"{BASE_URL}/api/overlay/data/alerts", params={"key": key, "after": cursor}).json()
        assert any(a["id"] == t["id"] for a in al["alerts"])
        g = s.get(f"{BASE_URL}/api/overlay/data/goal", params={"key": key}).json()
        assert g["current"] == after["goal_current"]

    def test_reject_flow(self, s, auth):
        t = self._create(s, 5000)
        s.post(f"{BASE_URL}/api/public/tips/{t['id']}/paid")
        r = s.post(f"{BASE_URL}/api/admin/tips/{t['id']}/reject", headers=auth)
        assert r.status_code == 200 and r.json()["status"] == "rejected"
        rej = s.get(f"{BASE_URL}/api/admin/tips?status=rejected", headers=auth).json()
        assert any(x["id"] == t["id"] for x in rej)
        assert s.get(f"{BASE_URL}/api/public/tips/{t['id']}").json()["status"] == "rejected"

    def test_404s(self, s, auth):
        assert s.post(f"{BASE_URL}/api/admin/tips/nope/approve", headers=auth).status_code == 404
        assert s.get(f"{BASE_URL}/api/public/tips/nope").status_code == 404
        assert s.post(f"{BASE_URL}/api/public/tips/nope/paid").status_code == 404


class TestOverlay:
    def test_wrong_key(self, s):
        assert s.get(f"{BASE_URL}/api/overlay/data/alerts", params={"key": "bad", "after": "9"}).status_code == 403
        assert s.get(f"{BASE_URL}/api/overlay/data/goal", params={"key": "bad"}).status_code == 403
        assert s.get(f"{BASE_URL}/api/overlay/alert", params={"key": "bad"}).status_code == 403

    def test_pages(self, s, settings):
        k = settings["overlay_key"]
        for p in ("/api/overlay/alert", "/api/overlay/goal"):
            r = s.get(f"{BASE_URL}{p}", params={"key": k})
            assert r.status_code == 200 and "<html" in r.text.lower()
        r = s.get(f"{BASE_URL}/api/tip")
        assert r.status_code == 200 and "tip-submit-button" in r.text

    def test_test_alert(self, s, auth, settings):
        cursor = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
        before = s.get(f"{BASE_URL}/api/admin/stats", headers=auth).json()["goal_current"]
        r = s.post(f"{BASE_URL}/api/admin/overlay/test", headers=auth)
        assert r.status_code == 200 and r.json()["is_test"] is True
        al = s.get(f"{BASE_URL}/api/overlay/data/alerts", params={"key": settings["overlay_key"], "after": cursor}).json()
        assert any(a["id"] == r.json()["id"] for a in al["alerts"])
        assert s.get(f"{BASE_URL}/api/admin/stats", headers=auth).json()["goal_current"] == before
        appr = s.get(f"{BASE_URL}/api/admin/tips?status=approved", headers=auth).json()
        assert not any(x["id"] == r.json()["id"] for x in appr)

    def test_settings_update_roundtrip(self, s, auth, settings):
        orig_alert, orig_goal = settings["alert"], settings["goal"]
        na = {**orig_alert, "template": "TEST_{name} kasih {amount}", "duration": 7, "animation": "slide"}
        ng = {**orig_goal, "title": "TEST_goal", "target": 777000}
        try:
            r = s.put(f"{BASE_URL}/api/admin/settings", headers=auth, json={"alert": na, "goal": ng})
            assert r.status_code == 200
            k = settings["overlay_key"]
            a = s.get(f"{BASE_URL}/api/overlay/data/alerts", params={"key": k, "after": "9"}).json()["config"]
            assert a["template"] == na["template"] and a["animation"] == "slide"
            g = s.get(f"{BASE_URL}/api/overlay/data/goal", params={"key": k}).json()["config"]
            assert g["title"] == "TEST_goal" and g["target"] == 777000
            bad = s.put(f"{BASE_URL}/api/admin/settings", headers=auth, json={"min_amount": 10})
            assert bad.status_code == 422
        finally:
            s.put(f"{BASE_URL}/api/admin/settings", headers=auth, json={"alert": orig_alert, "goal": orig_goal})

    def test_goal_reset(self, s, auth, settings):
        # Note: this resets goal_started_at (user-visible goal progress) — run last
        r = s.post(f"{BASE_URL}/api/admin/goal/reset", headers=auth)
        assert r.status_code == 200
        assert s.get(f"{BASE_URL}/api/admin/stats", headers=auth).json()["goal_current"] == 0
