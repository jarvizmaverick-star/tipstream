# TipStream iteration 2: QR overlay, goal milestones, test-celebration
import os
import pytest
import requests
from pymongo import MongoClient

BASE_URL = (os.environ.get("EXPO_BACKEND_URL") or os.environ.get("EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
PIN = "123456"
CREATED_TIP_IDS = []


def _mongo():
    env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
    return MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]


@pytest.fixture(scope="module")
def s():
    return requests.Session()


@pytest.fixture(scope="module")
def auth(s):
    r = s.post(f"{BASE_URL}/api/auth/login", json={"pin": PIN})
    if r.status_code != 200:
        pytest.skip("login failed")
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="module", autouse=True)
def original(s, auth):
    orig = s.get(f"{BASE_URL}/api/admin/settings", headers=auth).json()
    yield orig
    # restore settings + cleanup created tips by id
    s.put(f"{BASE_URL}/api/admin/settings", headers=auth, json={"goal": orig["goal"], "qr": orig["qr"]})
    if CREATED_TIP_IDS:
        _mongo().tips.delete_many({"id": {"$in": CREATED_TIP_IDS}})


# --- Settings: qr + goal milestones ---
class TestSettings:
    def test_settings_have_new_fields(self, original):
        assert set(["title", "subtitle", "qr_dark", "qr_light", "size", "show_link", "float_anim"]) <= set(original["qr"])
        g = original["goal"]
        assert isinstance(g["milestones"], list) and "celebrate" in g and "sound" in g

    def test_milestones_sorted_deduped_dropped_capped(self, s, auth, original):
        goal = dict(original["goal"], target=500000)
        ms = [{"amount": 300000, "label": "c"}, {"amount": 100000, "label": "a"}, {"amount": 100000, "label": "a2"},
              {"amount": 500000, "label": "eq"}, {"amount": 600000, "label": "over"}]
        ms += [{"amount": 10000 * i, "label": f"m{i}"} for i in range(1, 10)]
        goal["milestones"] = ms
        r = s.put(f"{BASE_URL}/api/admin/settings", headers=auth, json={"goal": goal})
        assert r.status_code == 200, r.text
        out = r.json()["goal"]["milestones"]
        amts = [m["amount"] for m in out]
        assert amts == sorted(amts) and len(amts) == len(set(amts)) and len(amts) <= 8
        assert all(a < 500000 for a in amts)
        got = s.get(f"{BASE_URL}/api/admin/settings", headers=auth).json()["goal"]["milestones"]
        assert got == out

    def test_qr_update_persists(self, s, auth, original):
        qr = dict(original["qr"], title="TEST_Scan", size=300, qr_dark="#111111", show_link=True)
        r = s.put(f"{BASE_URL}/api/admin/settings", headers=auth, json={"qr": qr})
        assert r.status_code == 200
        d = s.get(f"{BASE_URL}/api/overlay/data/qr", params={"key": original["overlay_key"]}).json()
        assert d["config"]["title"] == "TEST_Scan" and d["config"]["size"] == 300 and d["config"]["qr_dark"] == "#111111"
        assert "creator_name" in d

    @pytest.mark.parametrize("field", ["qr_dark", "bg_from", "text_color"])
    def test_qr_invalid_hex(self, s, auth, original, field):
        qr = dict(original["qr"], **{field: "red"})
        assert s.put(f"{BASE_URL}/api/admin/settings", headers=auth, json={"qr": qr}).status_code == 422

    def test_goal_invalid_hex(self, s, auth, original):
        goal = dict(original["goal"], bar_from="#12345G")
        assert s.put(f"{BASE_URL}/api/admin/settings", headers=auth, json={"goal": goal}).status_code == 422

    def test_qr_size_bounds(self, s, auth, original):
        for v in (50, 700):
            assert s.put(f"{BASE_URL}/api/admin/settings", headers=auth,
                         json={"qr": dict(original["qr"], size=v)}).status_code == 422


# --- QR overlay endpoints ---
class TestQrOverlay:
    def test_data_bad_key(self, s):
        assert s.get(f"{BASE_URL}/api/overlay/data/qr", params={"key": "bad"}).status_code == 403

    def test_page_html(self, s, original):
        r = s.get(f"{BASE_URL}/api/overlay/qr", params={"key": original["overlay_key"]})
        assert r.status_code == 200 and "text/html" in r.headers["content-type"] and 'id="img"' in r.text
        assert s.get(f"{BASE_URL}/api/overlay/qr", params={"key": "bad"}).status_code == 403

    def test_qr_png(self, s):
        r = s.get(f"{BASE_URL}/api/qr", params={"data": "https://x.test/api/tip", "dark": "#111111", "light": "#EEEEEE"})
        assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.content[:4] == b"\x89PNG"

    def test_qr_png_bad_color(self, s):
        assert s.get(f"{BASE_URL}/api/qr", params={"data": "x", "dark": "black"}).status_code == 422


# --- Goal celebration ---
class TestGoalCelebration:
    def test_test_celebration(self, s, auth, original):
        before = s.get(f"{BASE_URL}/api/overlay/data/goal", params={"key": original["overlay_key"]}).json()
        r = s.post(f"{BASE_URL}/api/admin/goal/test-celebration", headers=auth)
        assert r.status_code == 200 and r.json()["goal_test_at"]
        after = s.get(f"{BASE_URL}/api/overlay/data/goal", params={"key": original["overlay_key"]}).json()
        assert after["test_at"] == r.json()["goal_test_at"] and after["test_at"] != before["test_at"]
        assert isinstance(after["config"]["milestones"], list)

    def test_test_celebration_requires_auth(self, s):
        assert s.post(f"{BASE_URL}/api/admin/goal/test-celebration").status_code == 401

    def test_goal_data_bad_key(self, s):
        assert s.get(f"{BASE_URL}/api/overlay/data/goal", params={"key": "bad"}).status_code == 403

    def test_approved_tip_increments_goal(self, s, auth, original):
        k = original["overlay_key"]
        cur = s.get(f"{BASE_URL}/api/overlay/data/goal", params={"key": k}).json()["current"]
        r = s.post(f"{BASE_URL}/api/public/tips", json={"name": "TEST_ms", "amount": 5000})
        assert r.status_code == 200, r.text
        tid = r.json()["tip"]["id"]
        CREATED_TIP_IDS.append(tid)
        assert s.post(f"{BASE_URL}/api/public/tips/{tid}/paid").json()["status"] == "pending"
        assert s.post(f"{BASE_URL}/api/admin/tips/{tid}/approve", headers=auth).json()["status"] == "approved"
        new = s.get(f"{BASE_URL}/api/overlay/data/goal", params={"key": k}).json()["current"]
        assert new == cur + 5000
