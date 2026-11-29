# Iteration 7: sequential unique code (1..50 wrap), atomicity, persistence across restart, dynamic QRIS amount, regression
import os
import sys
import time
import base64
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
import qris  # noqa: E402

BASE_URL = (os.environ.get("EXPO_BACKEND_URL") or os.environ.get("EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
ENV = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
CREATED = []


def _mongo():
    return MongoClient(ENV["MONGO_URL"].strip('"'))[ENV["DB_NAME"].strip('"')]


def _token():
    t = datetime.now(timezone.utc)
    return jwt.encode({"sub": "admin", "iat": t, "exp": t + timedelta(hours=2)}, ENV["JWT_SECRET"].strip('"'), algorithm="HS256")


AUTH = {"Authorization": f"Bearer {_token()}"}


def nxt(c):
    return c % 50 + 1


def mk(name="TEST_seq", amount=None):
    amt = amount or max(5000, MIN)
    r = requests.post(f"{BASE_URL}/api/public/tips", json={"name": name, "amount": amt, "message": ""}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED.append(d["tip"]["id"])
    return d


MIN = requests.get(f"{BASE_URL}/api/public/profile", timeout=30).json().get("min_amount", 1000)


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    if CREATED:
        _mongo().tips.delete_many({"id": {"$in": CREATED}})


# Sequential codes, total = amount + code, range 1..50
def test_sequential_and_total():
    codes = []
    for _ in range(5):
        d = mk()
        t = d["tip"]
        assert 1 <= t["unique_code"] <= 50
        assert t["total"] == t["amount"] + t["unique_code"]
        codes.append(t["unique_code"])
    for a, b in zip(codes, codes[1:]):
        assert b == nxt(a), codes


# Wrap-around: drive past 50 -> 1
def test_wraparound_50_to_1():
    codes = [mk()["tip"]["unique_code"] for _ in range(52)]
    for a, b in zip(codes, codes[1:]):
        assert b == nxt(a), codes
    assert 50 in codes
    i = codes.index(50)
    if i + 1 < len(codes):
        assert codes[i + 1] == 1
    # counter doc matches last code
    doc = _mongo().counters.find_one({"_id": "unique_code"})
    assert doc and (doc["seq"] - 1) % 50 + 1 == codes[-1]


# Concurrency: 20 parallel creates -> distinct, consecutive codes
def test_concurrent_distinct():
    before = _mongo().counters.find_one({"_id": "unique_code"})["seq"]
    with ThreadPoolExecutor(20) as ex:
        res = list(ex.map(lambda i: mk(name=f"TEST_par{i}"), range(20)))
    codes = [r["tip"]["unique_code"] for r in res]
    assert len(set(codes)) == 20, codes
    expected = {(s - 1) % 50 + 1 for s in range(before + 1, before + 21)}
    assert set(codes) == expected, (sorted(codes), sorted(expected))
    after = _mongo().counters.find_one({"_id": "unique_code"})["seq"]
    assert after == before + 20


# Dynamic QRIS contains tag 54 == total, valid CRC
def test_dynamic_qris_amount():
    d = mk()
    s = _mongo().settings.find_one({}, {"qris_payload": 1}) or {}
    payload = s.get("qris_payload")
    if not payload:
        pytest.skip("no qris_payload in settings doc")
    dyn = qris.to_dynamic(payload, d["tip"]["total"])
    qris.validate(dyn)
    tags = dict(qris.parse_tlv(dyn))
    assert tags["54"] == str(d["tip"]["total"])
    assert tags["01"] == "12"
    assert d["qr"].startswith("data:image/png;base64,")
    # decode returned QR image and compare
    try:
        txt = qris.decode_image(base64.b64decode(d["qr"].split(",", 1)[1]))
        assert txt == dyn
        assert dict(qris.parse_tlv(txt))["54"] == str(d["tip"]["total"])
    except ValueError:
        pytest.fail("Could not decode returned QR image")


# Persistence across backend restart
def test_counter_survives_restart():
    last = mk()["tip"]["unique_code"]
    subprocess.run(["sudo", "supervisorctl", "restart", "backend"], check=True, capture_output=True)
    for _ in range(40):
        try:
            if requests.get(f"{BASE_URL}/api/public/profile", timeout=5).status_code == 200:
                break
        except Exception:
            pass
        time.sleep(1)
    code = mk()["tip"]["unique_code"]
    assert code == nxt(last), (last, code)


# Regression: claim paid + admin approve
def test_claim_and_approve():
    d = mk()
    tid = d["tip"]["id"]
    r = requests.post(f"{BASE_URL}/api/public/tips/{tid}/paid", timeout=30)
    assert r.status_code == 200 and r.json()["status"] == "pending"
    r = requests.post(f"{BASE_URL}/api/admin/tips/{tid}/approve", headers=AUTH, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["status"] == "approved" and j["unique_code"] == d["tip"]["unique_code"] and j["total"] == d["tip"]["total"]
    assert requests.get(f"{BASE_URL}/api/public/tips/{tid}", timeout=30).json()["status"] == "approved"


# Regression: below-min rejected and does NOT consume a code
def test_below_min_no_consume():
    before = _mongo().counters.find_one({"_id": "unique_code"})["seq"]
    r = requests.post(f"{BASE_URL}/api/public/tips", json={"name": "TEST_low", "amount": MIN - 1, "message": ""}, timeout=30)
    assert r.status_code in (400, 422)
    assert _mongo().counters.find_one({"_id": "unique_code"})["seq"] == before


# Regression: overlay test alert unaffected (no code consumed)
def test_overlay_test_alert():
    before = _mongo().counters.find_one({"_id": "unique_code"})["seq"]
    r = requests.post(f"{BASE_URL}/api/admin/overlay/test", headers=AUTH, timeout=30)
    assert r.status_code == 200
    CREATED.append(r.json()["id"])
    assert r.json()["is_test"] is True
    assert _mongo().counters.find_one({"_id": "unique_code"})["seq"] == before
