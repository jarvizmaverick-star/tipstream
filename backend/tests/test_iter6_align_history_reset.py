# TipStream iteration 6: overlay alignment, monthly history, goal reset, tip page w/o admin session
import os
import re
import time
import json
from datetime import datetime, timedelta, timezone
import jwt
import pytest
import requests
from pymongo import MongoClient

BASE_URL = (os.environ.get("EXPO_BACKEND_URL") or os.environ.get("EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
ENV = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
CREATED = []
SNAP = "/tmp/iter6_settings_snapshot.json"


def _mongo():
    return MongoClient(ENV["MONGO_URL"].strip('"'))[ENV["DB_NAME"].strip('"')]


def _token():
    t = datetime.now(timezone.utc)
    return jwt.encode({"sub": "admin", "iat": t, "exp": t + timedelta(hours=2)}, ENV["JWT_SECRET"].strip('"'), algorithm="HS256")


@pytest.fixture(scope="module")
def s():
    return requests.Session()


@pytest.fixture(scope="module")
def auth():
    return {"Authorization": f"Bearer {_token()}"}


@pytest.fixture(scope="module", autouse=True)
def original(s, auth):
    orig = s.get(f"{BASE_URL}/api/admin/settings", headers=auth).json()
    if not os.path.exists(SNAP):
        json.dump(orig, open(SNAP, "w"))
    yield orig
    s.put(f"{BASE_URL}/api/admin/settings", headers=auth,
          json={"alert": orig["alert"], "goal": orig["goal"], "qr": orig["qr"]})
    if CREATED:
        _mongo().tips.delete_many({"id": {"$in": CREATED}})


# --- Alignment ---
def test_alignment_defaults_present(original):
    a, g, q = original["alert"], original["goal"], original["qr"]
    assert (a["align_h"], a["align_v"]) == ("center", "center")
    assert (g["align_h"], g["align_v"]) == ("center", "top")
    assert (q["align_h"], q["align_v"]) == ("right", "bottom")


def test_alignment_save_and_overlay_data(s, auth, original):
    body = {"alert": {**original["alert"], "align_h": "left", "align_v": "bottom"},
            "goal": {**original["goal"], "align_h": "right", "align_v": "center"},
            "qr": {**original["qr"], "align_h": "left", "align_v": "top"}}
    r = s.put(f"{BASE_URL}/api/admin/settings", headers=auth, json=body)
    assert r.status_code == 200, r.text
    d = s.get(f"{BASE_URL}/api/admin/settings", headers=auth).json()
    assert d["alert"]["align_h"] == "left" and d["alert"]["align_v"] == "bottom"
    assert d["goal"]["align_h"] == "right" and d["goal"]["align_v"] == "center"
    assert d["qr"]["align_h"] == "left" and d["qr"]["align_v"] == "top"
    # colors untouched
    assert d["alert"]["bg_from"] == original["alert"]["bg_from"]
    key = d["overlay_key"]
    for kind, exp in [("alerts", ("left", "bottom")), ("goal", ("right", "center")), ("qr", ("left", "top"))]:
        c = s.get(f"{BASE_URL}/api/overlay/data/{kind}?key={key}&after=9").json()["config"]
        assert (c["align_h"], c["align_v"]) == exp, kind


@pytest.mark.parametrize("section,field,val", [("alert", "align_h", "middle"), ("goal", "align_v", "left"), ("qr", "align_h", "")])
def test_alignment_invalid_422(s, auth, original, section, field, val):
    r = s.put(f"{BASE_URL}/api/admin/settings", headers=auth, json={section: {**original[section], field: val}})
    assert r.status_code == 422


def test_overlay_pages_contain_align(s, original):
    key = original["overlay_key"]
    for p in ("alert", "goal", "qr"):
        r = s.get(f"{BASE_URL}/api/overlay/{p}?key={key}")
        assert r.status_code == 200 and "align(" in r.text


# --- History ---
def test_history_requires_auth(s):
    assert s.get(f"{BASE_URL}/api/admin/history/months").status_code == 401
    assert s.get(f"{BASE_URL}/api/admin/history?month=2026-11").status_code == 401


def test_history_months_shape(s, auth):
    r = s.get(f"{BASE_URL}/api/admin/history/months", headers=auth)
    assert r.status_code == 200
    rows = r.json()
    assert isinstance(rows, list)
    for x in rows:
        assert re.match(r"^\d{4}-\d{2}$", x["month"]) and isinstance(x["total"], int)
        assert isinstance(x["count"], int) and isinstance(x["rejected"], int)
    assert [x["month"] for x in rows] == sorted([x["month"] for x in rows], reverse=True)


@pytest.mark.parametrize("m", ["2026-1", "abc", "202611", "2026/11"])
def test_history_invalid_month_422(s, auth, m):
    assert s.get(f"{BASE_URL}/api/admin/history", headers=auth, params={"month": m}).status_code == 422


def test_history_invalid_status_422(s, auth):
    assert s.get(f"{BASE_URL}/api/admin/history", headers=auth, params={"month": "2026-11", "status": "pending"}).status_code == 422


def test_history_month_13_rejected(s, auth):
    # semantic validation: month 13 should be 422 (regex-only allows it)
    r = s.get(f"{BASE_URL}/api/admin/history", headers=auth, params={"month": "2026-13"})
    assert r.status_code == 422, f"got {r.status_code}"


def test_history_consistency_with_months(s, auth):
    rows = s.get(f"{BASE_URL}/api/admin/history/months", headers=auth).json()
    for x in rows[:3]:
        a = s.get(f"{BASE_URL}/api/admin/history", headers=auth, params={"month": x["month"]}).json()
        assert a["total"] == x["total"] and a["count"] == x["count"]
        assert all(t["status"] == "approved" and not t["is_test"] for t in a["tips"])
        rj = s.get(f"{BASE_URL}/api/admin/history", headers=auth, params={"month": x["month"], "status": "rejected"}).json()
        assert rj["count"] == x["rejected"]
        if a["count"]:
            assert a["average"] == a["total"] // a["count"] and a["top_supporter"]["name"]


# --- Public tip flow without admin session + history + jakarta month + goal reset ---
def test_public_tip_flow_no_auth_and_history(s, auth):
    pub = requests.Session()  # no auth header
    assert pub.get(f"{BASE_URL}/api/tip").status_code == 200
    prof = pub.get(f"{BASE_URL}/api/public/profile").json()
    assert prof["qris_ready"] is True
    before = {x["month"]: x for x in s.get(f"{BASE_URL}/api/admin/history/months", headers=auth).json()}
    r = pub.post(f"{BASE_URL}/api/public/tips", json={"name": "TEST_iter6", "amount": 12345, "message": ""})
    assert r.status_code == 200, r.text
    tip = r.json()["tip"]
    CREATED.append(tip["id"])
    p = pub.post(f"{BASE_URL}/api/public/tips/{tip['id']}/paid").json()
    assert p["status"] == "pending" and p["updated"] is True
    pend = s.get(f"{BASE_URL}/api/admin/tips?status=pending", headers=auth).json()
    assert any(t["id"] == tip["id"] for t in pend)
    assert s.post(f"{BASE_URL}/api/admin/tips/{tip['id']}/approve", headers=auth).status_code == 200
    month = (datetime.fromisoformat(tip["created_at"]) + timedelta(hours=7)).strftime("%Y-%m")
    after = {x["month"]: x for x in s.get(f"{BASE_URL}/api/admin/history/months", headers=auth).json()}
    b = before.get(month, {"total": 0, "count": 0})
    assert after[month]["total"] == b["total"] + 12345 and after[month]["count"] == b["count"] + 1
    h = s.get(f"{BASE_URL}/api/admin/history", headers=auth, params={"month": month}).json()
    assert any(t["id"] == tip["id"] for t in h["tips"])


def test_jakarta_month_boundary(s, auth):
    # insert a tip created 2025-01-31T18:30Z (=2025-02-01 01:30 WIB) -> should count in 2025-02
    db = _mongo()
    tid = "TEST_iter6_boundary"
    CREATED.append(tid)
    db.tips.insert_one({"id": tid, "name": "TEST_boundary", "amount": 1000, "unique_code": 1, "total": 1001,
                        "message": "", "status": "approved", "is_test": False,
                        "created_at": "2025-01-31T18:30:00+00:00", "approved_at": "2025-01-31T18:31:00+00:00", "claimed_at": ""})
    h = s.get(f"{BASE_URL}/api/admin/history", headers=auth, params={"month": "2025-02"}).json()
    assert any(t["id"] == tid for t in h["tips"])
    h1 = s.get(f"{BASE_URL}/api/admin/history", headers=auth, params={"month": "2025-01"}).json()
    assert not any(t["id"] == tid for t in h1["tips"])


def test_goal_reset(s, auth):
    assert s.post(f"{BASE_URL}/api/admin/goal/reset").status_code == 401
    r = s.post(f"{BASE_URL}/api/admin/goal/reset", headers=auth)
    assert r.status_code == 200 and "goal_started_at" in r.json()
    st = s.get(f"{BASE_URL}/api/admin/stats", headers=auth).json()
    assert st["goal_current"] == 0
    key = r.json()["overlay_key"]
    assert s.get(f"{BASE_URL}/api/overlay/data/goal?key={key}").json().get("current", 0) == 0
