# Iteration 9: AlertConfig.show_bg (background vs no-background tip alert) persistence + overlay data
import os
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests

ENV = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
FE = dict(l.strip().split("=", 1) for l in open("/app/frontend/.env") if "=" in l)
BASE_URL = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or FE["EXPO_PUBLIC_BACKEND_URL"]).strip('"').rstrip("/")


def _token():
    t = datetime.now(timezone.utc)
    return jwt.encode({"sub": "admin", "iat": t, "exp": t + timedelta(hours=2)}, ENV["JWT_SECRET"].strip('"'), algorithm="HS256")


@pytest.fixture(scope="module")
def client():
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {_token()}"})
    return s


@pytest.fixture(scope="module")
def original(client):
    r = client.get(f"{BASE_URL}/api/admin/settings")
    assert r.status_code == 200
    s = r.json()
    yield s
    # restore original alert config with show_bg=true
    a = dict(s["alert"]); a["show_bg"] = True
    client.put(f"{BASE_URL}/api/admin/settings", json={"alert": a}).raise_for_status()


# Settings: show_bg defaults / exists
def test_show_bg_present_in_settings(original):
    assert "show_bg" in original["alert"]
    assert isinstance(original["alert"]["show_bg"], bool)


# Settings: PUT show_bg=false persists and other fields unchanged
def test_put_show_bg_false_persists(client, original):
    a = dict(original["alert"]); a["show_bg"] = False
    r = client.put(f"{BASE_URL}/api/admin/settings", json={"alert": a})
    assert r.status_code == 200
    assert r.json()["alert"]["show_bg"] is False
    g = client.get(f"{BASE_URL}/api/admin/settings").json()["alert"]
    assert g["show_bg"] is False
    for k, v in original["alert"].items():
        if k != "show_bg":
            assert g[k] == v, k


# Overlay data: config includes show_bg=false
def test_overlay_data_has_show_bg_false(client, original):
    r = requests.get(f"{BASE_URL}/api/overlay/data/alerts", params={"key": original["overlay_key"], "after": "9"})
    assert r.status_code == 200
    assert r.json()["config"]["show_bg"] is False


# Settings: PUT without show_bg key -> falls back to default true
def test_put_without_show_bg_defaults_true(client, original):
    a = dict(original["alert"]); a.pop("show_bg", None)
    r = client.put(f"{BASE_URL}/api/admin/settings", json={"alert": a})
    assert r.status_code == 200
    assert r.json()["alert"]["show_bg"] is True


# Validation: non-boolean show_bg rejected
def test_put_invalid_show_bg_422(client, original):
    a = dict(original["alert"]); a["show_bg"] = "maybe"
    r = client.put(f"{BASE_URL}/api/admin/settings", json={"alert": a})
    assert r.status_code == 422


# Settings: show_bg=true restored and visible in overlay data
def test_put_show_bg_true_overlay(client, original):
    a = dict(original["alert"]); a["show_bg"] = True
    assert client.put(f"{BASE_URL}/api/admin/settings", json={"alert": a}).json()["alert"]["show_bg"] is True
    r = requests.get(f"{BASE_URL}/api/overlay/data/alerts", params={"key": original["overlay_key"], "after": "9"})
    assert r.json()["config"]["show_bg"] is True


# Auth: settings PUT without token rejected
def test_put_requires_auth(original):
    r = requests.put(f"{BASE_URL}/api/admin/settings", json={"alert": original["alert"]})
    assert r.status_code in (401, 403)
