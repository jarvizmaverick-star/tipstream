# TipStream iteration 3: custom tip message (Settings.message + public tips message validation)
import os
import pytest
import requests
from pymongo import MongoClient

BASE_URL = (os.environ.get("EXPO_BACKEND_URL") or os.environ.get("EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
PIN = "123456"
CREATED = []
DEFAULT_MSG = {"enabled": True, "label": "Pesan untuk streamer", "placeholder": "Tulis pesan yang akan muncul di live",
               "max_length": 150, "min_amount": 0, "blocked_words": []}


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
def cleanup(s, auth):
    yield
    s.put(f"{BASE_URL}/api/admin/settings", headers=auth, json={"message": DEFAULT_MSG})
    if CREATED:
        _mongo().tips.delete_many({"id": {"$in": CREATED}})


def put_msg(s, auth, **kw):
    r = s.put(f"{BASE_URL}/api/admin/settings", headers=auth, json={"message": {**DEFAULT_MSG, **kw}})
    assert r.status_code == 200, r.text
    return r.json()


def tip(s, amount, message, name="TEST_msg"):
    r = s.post(f"{BASE_URL}/api/public/tips", json={"name": name, "amount": amount, "message": message})
    if r.status_code == 200:
        CREATED.append(r.json()["tip"]["id"])
    return r


# --- Settings ---
def test_settings_blocked_words_normalized(s, auth):
    d = put_msg(s, auth, blocked_words=["  Anjing ", "anjing", "BODOH", "", "  "])
    assert d["message"]["blocked_words"] == ["anjing", "bodoh"]
    g = s.get(f"{BASE_URL}/api/admin/settings", headers=auth).json()
    assert g["message"]["blocked_words"] == ["anjing", "bodoh"]


@pytest.mark.parametrize("ml", [19, 301])
def test_settings_max_length_bounds(s, auth, ml):
    r = s.put(f"{BASE_URL}/api/admin/settings", headers=auth, json={"message": {**DEFAULT_MSG, "max_length": ml}})
    assert r.status_code == 422


def test_settings_requires_auth(s):
    r = s.put(f"{BASE_URL}/api/admin/settings", json={"message": DEFAULT_MSG})
    assert r.status_code in (401, 403)


def test_public_profile_message_without_blocked(s, auth):
    put_msg(s, auth, label="TEST_label", placeholder="TEST_ph", max_length=60, min_amount=10000, blocked_words=["x"])
    p = s.get(f"{BASE_URL}/api/public/profile").json()
    assert p["message"] == {"enabled": True, "label": "TEST_label", "placeholder": "TEST_ph", "max_length": 60,
                            "min_amount": 10000}
    assert set(p["alert"].keys()) == {"template", "show_message", "bg_from", "bg_to", "text_color",
                                      "accent_color", "radius", "min_amount"}


# --- Public tips message rules ---
def test_message_dropped_when_disabled(s, auth):
    put_msg(s, auth, enabled=False)
    r = tip(s, 5000, "halo streamer")
    assert r.status_code == 200
    assert r.json()["tip"]["message"] == ""
    assert s.get(f"{BASE_URL}/api/public/profile").json()["message"]["enabled"] is False


def test_message_below_min_amount_400(s, auth):
    put_msg(s, auth, min_amount=20000)
    r = tip(s, 10000, "halo")
    assert r.status_code == 400
    assert "20.000" in r.json()["detail"]


def test_empty_message_low_amount_ok(s, auth):
    put_msg(s, auth, min_amount=20000)
    r = tip(s, 10000, "   ")
    assert r.status_code == 200 and r.json()["tip"]["message"] == ""


def test_message_at_min_amount_ok(s, auth):
    put_msg(s, auth, min_amount=20000)
    r = tip(s, 20000, "pas minimal")
    assert r.status_code == 200 and r.json()["tip"]["message"] == "pas minimal"


def test_message_too_long_400(s, auth):
    put_msg(s, auth, max_length=20)
    assert tip(s, 5000, "a" * 21).status_code == 400
    r = tip(s, 5000, "b" * 20)
    assert r.status_code == 200 and r.json()["tip"]["message"] == "b" * 20


def test_blocked_words_censored_and_whitespace_collapsed(s, auth):
    put_msg(s, auth, blocked_words=["bodoh"])
    r = tip(s, 5000, "  kamu   BODOH \n\n sekali Bodoh  ")
    assert r.status_code == 200
    m = r.json()["tip"]["message"]
    assert "bodoh" not in m.lower() and "*" in m
    assert "  " not in m and "\n" not in m and m == m.strip()


def test_message_persisted_and_in_admin_and_overlay(s, auth):
    put_msg(s, auth)
    r = tip(s, 25000, "TEST pesan overlay")
    t = r.json()["tip"]
    s.post(f"{BASE_URL}/api/public/tips/{t['id']}/paid")
    pend = s.get(f"{BASE_URL}/api/admin/tips?status=pending", headers=auth).json()
    assert any(x["id"] == t["id"] and x["message"] == "TEST pesan overlay" for x in pend)
    key = s.get(f"{BASE_URL}/api/admin/settings", headers=auth).json()["overlay_key"]
    before = s.get(f"{BASE_URL}/api/overlay/data/alerts", params={"key": key, "after": "2000-01-01"}).json()["server_time"]
    a = s.post(f"{BASE_URL}/api/admin/tips/{t['id']}/approve", headers=auth)
    assert a.status_code == 200 and a.json()["message"] == "TEST pesan overlay"
    al = s.get(f"{BASE_URL}/api/overlay/data/alerts", params={"key": key, "after": before}).json()["alerts"]
    assert any(x["id"] == t["id"] and x["message"] == "TEST pesan overlay" for x in al)
