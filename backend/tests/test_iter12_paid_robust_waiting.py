# Iteration 12: 60-min pay window, /paid idempotency regardless of age, admin move-to-pending & waiting list
import os
import time
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")
BASE_URL = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ.get("EXPO_BACKEND_URL")).rstrip("/")
API = f"{BASE_URL}/api"

mongo = MongoClient(os.environ["MONGO_URL"])
tips_col = mongo[os.environ["DB_NAME"]]["tips"]
CREATED = []


def admin_token():
    t = datetime.now(timezone.utc)
    return jwt.encode({"sub": "admin", "iat": t, "exp": t + timedelta(hours=2)}, os.environ["JWT_SECRET"], algorithm="HS256")


@pytest.fixture(scope="module")
def auth():
    return {"Authorization": f"Bearer {admin_token()}"}


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    if CREATED:
        tips_col.delete_many({"id": {"$in": CREATED}})


def new_tip(name="TEST_iter12"):
    r = requests.post(f"{API}/public/tips", json={"name": name, "amount": 10000, "message": ""})
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED.append(d["tip"]["id"])
    return d


def parse(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


# ---- Pay window ----
def test_expires_at_is_60_min():
    d = new_tip()
    delta = parse(d["expires_at"]) - parse(d["tip"]["created_at"])
    assert abs(delta.total_seconds() - 3600) < 2
    assert d["tip"]["status"] == "waiting"


# ---- Public /paid ----
def test_paid_old_tip_moves_to_pending_and_idempotent():
    d = new_tip()
    tid = d["tip"]["id"]
    old = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
    tips_col.update_one({"id": tid}, {"$set": {"created_at": old}})
    r = requests.post(f"{API}/public/tips/{tid}/paid")
    assert r.status_code == 200
    assert r.json() == {"status": "pending", "updated": True}
    doc = tips_col.find_one({"id": tid})
    assert doc["status"] == "pending" and doc.get("claimed_at")
    first_claim = doc["claimed_at"]
    for _ in range(2):
        r2 = requests.post(f"{API}/public/tips/{tid}/paid")
        assert r2.status_code == 200
        assert r2.json() == {"status": "pending", "updated": False}
    assert tips_col.find_one({"id": tid})["claimed_at"] == first_claim
    assert requests.get(f"{API}/public/tips/{tid}").json()["status"] == "pending"


def test_paid_on_approved_and_rejected(auth):
    a = new_tip()["tip"]["id"]
    b = new_tip()["tip"]["id"]
    assert requests.post(f"{API}/admin/tips/{a}/approve", headers=auth).status_code == 200
    assert requests.post(f"{API}/admin/tips/{b}/reject", headers=auth).status_code == 200
    ra = requests.post(f"{API}/public/tips/{a}/paid")
    rb = requests.post(f"{API}/public/tips/{b}/paid")
    assert ra.status_code == 200 and ra.json()["status"] == "approved" and ra.json()["updated"] is False
    assert rb.status_code == 200 and rb.json()["status"] == "rejected" and rb.json()["updated"] is False


def test_paid_unknown_404():
    r = requests.post(f"{API}/public/tips/does-not-exist-xyz/paid")
    assert r.status_code == 404


# ---- Admin move-to-pending ----
def test_admin_list_waiting_contains_new_tip(auth):
    tid = new_tip()["tip"]["id"]
    r = requests.get(f"{API}/admin/tips", params={"status": "waiting"}, headers=auth)
    assert r.status_code == 200
    lst = r.json()
    assert all(t["status"] == "waiting" for t in lst)
    assert tid in [t["id"] for t in lst]


def test_admin_move_to_pending_flow(auth):
    tid = new_tip()["tip"]["id"]
    r = requests.post(f"{API}/admin/tips/{tid}/move-to-pending", headers=auth)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "pending" and body["claimed_at"]
    assert "moved_by_admin" not in body and "_id" not in body
    # idempotent
    r2 = requests.post(f"{API}/admin/tips/{tid}/move-to-pending", headers=auth)
    assert r2.status_code == 200 and r2.json()["status"] == "pending"
    pend = requests.get(f"{API}/admin/tips", params={"status": "pending"}, headers=auth).json()
    assert tid in [t["id"] for t in pend]
    waiting = requests.get(f"{API}/admin/tips", params={"status": "waiting"}, headers=auth).json()
    assert tid not in [t["id"] for t in waiting]


def test_admin_move_to_pending_processed_400(auth):
    a = new_tip()["tip"]["id"]
    b = new_tip()["tip"]["id"]
    requests.post(f"{API}/admin/tips/{a}/approve", headers=auth)
    requests.post(f"{API}/admin/tips/{b}/reject", headers=auth)
    for tid, st in ((a, "approved"), (b, "rejected")):
        r = requests.post(f"{API}/admin/tips/{tid}/move-to-pending", headers=auth)
        assert r.status_code == 400
        assert tips_col.find_one({"id": tid})["status"] == st


def test_admin_move_to_pending_404_and_401(auth):
    assert requests.post(f"{API}/admin/tips/nope-xyz/move-to-pending", headers=auth).status_code == 404
    tid = new_tip()["tip"]["id"]
    r = requests.post(f"{API}/admin/tips/{tid}/move-to-pending")
    assert r.status_code == 401
    assert tips_col.find_one({"id": tid})["status"] == "waiting"


def test_admin_reject_waiting_tip(auth):
    tid = new_tip()["tip"]["id"]
    r = requests.post(f"{API}/admin/tips/{tid}/reject", headers=auth)
    assert r.status_code == 200 and r.json()["status"] == "rejected"
