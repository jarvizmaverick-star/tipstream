# Iteration 13: DELETE /api/admin/tips/{id} (hard delete) + effect on history/months/stats
import os
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from dotenv import dotenv_values

FE = dotenv_values("/app/frontend/.env")
BASE_URL = (os.environ.get("EXPO_BACKEND_URL") or FE.get("EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
SECRET = dotenv_values("/app/backend/.env")["JWT_SECRET"]


def _token():
    t = datetime.now(timezone.utc)
    return jwt.encode({"sub": "admin", "iat": t, "exp": t + timedelta(days=1)}, SECRET, algorithm="HS256")


@pytest.fixture(scope="module")
def admin():
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {_token()}"})
    return s


@pytest.fixture(scope="module")
def min_amount():
    r = requests.get(f"{BASE_URL}/api/public/profile")
    assert r.status_code == 200
    return max(int(r.json().get("min_amount", 1000)), 1000)


CREATED: list[str] = []


def _make_tip(admin, amount, approve=True):
    name = f"TEST_DEL_{uuid.uuid4().hex[:6]}"
    r = requests.post(f"{BASE_URL}/api/public/tips", json={"name": name, "amount": amount, "message": "TEST_DEL msg"})
    assert r.status_code == 200, r.text
    tid = r.json()["tip"]["id"]
    CREATED.append(tid)
    assert requests.post(f"{BASE_URL}/api/public/tips/{tid}/paid").json()["status"] == "pending"
    r = admin.post(f"{BASE_URL}/api/admin/tips/{tid}/{'approve' if approve else 'reject'}")
    assert r.status_code == 200, r.text
    return tid, name, r.json()


def _month(created_at: str) -> str:
    d = datetime.fromisoformat(created_at.replace("Z", "+00:00")) + timedelta(hours=7)
    return d.strftime("%Y-%m")


def _months_row(admin, month):
    rows = admin.get(f"{BASE_URL}/api/admin/history/months").json()
    return next((r for r in rows if r["month"] == month), {"total": 0, "count": 0, "rejected": 0})


@pytest.fixture(scope="module", autouse=True)
def cleanup(admin):
    yield
    for tid in CREATED:
        admin.delete(f"{BASE_URL}/api/admin/tips/{tid}")


class TestDeleteAuth:
    def test_no_token_401(self):
        r = requests.delete(f"{BASE_URL}/api/admin/tips/{uuid.uuid4()}")
        assert r.status_code == 401

    def test_bad_token_401(self):
        r = requests.delete(f"{BASE_URL}/api/admin/tips/{uuid.uuid4()}", headers={"Authorization": "Bearer abc"})
        assert r.status_code == 401

    def test_unknown_id_404(self, admin):
        r = admin.delete(f"{BASE_URL}/api/admin/tips/{uuid.uuid4()}")
        assert r.status_code == 404
        assert r.json()["detail"] == "Tip tidak ditemukan"


class TestDeleteApproved:
    def test_delete_approved_updates_history_months_stats(self, admin, min_amount):
        amount = min_amount + 7
        tid, name, tip = _make_tip(admin, amount, approve=True)
        month = _month(tip["created_at"])
        h_before = admin.get(f"{BASE_URL}/api/admin/history", params={"month": month}).json()
        assert any(t["id"] == tid for t in h_before["tips"])
        m_before = _months_row(admin, month)
        s_before = admin.get(f"{BASE_URL}/api/admin/stats").json()

        r = admin.delete(f"{BASE_URL}/api/admin/tips/{tid}")
        assert r.status_code == 200
        assert r.json() == {"ok": True}

        h_after = admin.get(f"{BASE_URL}/api/admin/history", params={"month": month}).json()
        assert not any(t["id"] == tid for t in h_after["tips"])
        assert h_after["count"] == h_before["count"] - 1
        assert h_after["total"] == h_before["total"] - amount
        m_after = _months_row(admin, month)
        assert m_after["count"] == m_before["count"] - 1
        assert m_after["total"] == m_before["total"] - amount
        s_after = admin.get(f"{BASE_URL}/api/admin/stats").json()
        assert s_after["today_total"] == s_before["today_total"] - amount
        assert s_after["today_count"] == s_before["today_count"] - 1
        assert s_after["goal_current"] <= s_before["goal_current"]
        print("goal before/after", s_before["goal_current"], s_after["goal_current"])

        # second delete -> 404; public status -> 404
        assert admin.delete(f"{BASE_URL}/api/admin/tips/{tid}").status_code == 404
        assert requests.get(f"{BASE_URL}/api/public/tips/{tid}").status_code == 404


class TestDeleteRejected:
    def test_delete_rejected_updates_rejected_count(self, admin, min_amount):
        tid, name, tip = _make_tip(admin, min_amount, approve=False)
        month = _month(tip["created_at"])
        m_before = _months_row(admin, month)
        h_before = admin.get(f"{BASE_URL}/api/admin/history", params={"month": month, "status": "rejected"}).json()
        assert any(t["id"] == tid for t in h_before["tips"])
        r = admin.delete(f"{BASE_URL}/api/admin/tips/{tid}")
        assert r.status_code == 200 and r.json()["ok"] is True
        h_after = admin.get(f"{BASE_URL}/api/admin/history", params={"month": month, "status": "rejected"}).json()
        assert not any(t["id"] == tid for t in h_after["tips"])
        assert _months_row(admin, month)["rejected"] == m_before["rejected"] - 1


class TestRegressionDecide:
    def test_approve_reject_move_still_work(self, admin, min_amount):
        r = requests.post(f"{BASE_URL}/api/public/tips", json={"name": f"TEST_DEL_{uuid.uuid4().hex[:6]}", "amount": min_amount})
        tid = r.json()["tip"]["id"]
        CREATED.append(tid)
        mv = admin.post(f"{BASE_URL}/api/admin/tips/{tid}/move-to-pending")
        assert mv.status_code == 200 and mv.json()["status"] == "pending"
        ap = admin.post(f"{BASE_URL}/api/admin/tips/{tid}/approve")
        assert ap.status_code == 200 and ap.json()["status"] == "approved"
        assert admin.post(f"{BASE_URL}/api/admin/tips/{tid}/reject").status_code == 400
