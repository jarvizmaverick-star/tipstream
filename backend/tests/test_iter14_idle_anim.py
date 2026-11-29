# Iteration 14: Tip Alert idle animation (AlertConfig.idle_anim) persistence, validation, overlay data/page
import json
import os
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from dotenv import dotenv_values

BASE = dotenv_values("/app/frontend/.env")["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
SECRET = dotenv_values("/app/backend/.env")["JWT_SECRET"]
_t = datetime.now(timezone.utc)
TOKEN = jwt.encode({"sub": "admin", "iat": _t, "exp": _t + timedelta(hours=2)}, SECRET, algorithm="HS256")
H = {"Authorization": f"Bearer {TOKEN}"}
BACKUP = "/tmp/iter14_alert_backup.json"
VALID = ["none", "float", "pulse", "shake", "wiggle", "bounce", "glow", "swing"]


@pytest.fixture(scope="module")
def original():
    s = requests.get(f"{BASE}/api/admin/settings", headers=H).json()
    alert = s["alert"]
    if not os.path.exists(BACKUP):
        with open(BACKUP, "w") as f:
            json.dump(alert, f)
    with open(BACKUP) as f:
        orig = json.load(f)
    yield {"alert": orig, "key": s["overlay_key"]}
    r = requests.put(f"{BASE}/api/admin/settings", headers=H, json={"alert": orig})
    assert r.status_code == 200
    assert r.json()["alert"] == orig


# Default / field present
def test_settings_has_idle_anim(original):
    s = requests.get(f"{BASE}/api/admin/settings", headers=H).json()
    assert s["alert"]["idle_anim"] in VALID


# Persist each valid value and verify via GET + overlay data
@pytest.mark.parametrize("val", VALID)
def test_idle_anim_persist(original, val):
    body = {"alert": {**original["alert"], "idle_anim": val}}
    r = requests.put(f"{BASE}/api/admin/settings", headers=H, json=body)
    assert r.status_code == 200, r.text
    assert r.json()["alert"]["idle_anim"] == val
    g = requests.get(f"{BASE}/api/admin/settings", headers=H).json()
    assert g["alert"]["idle_anim"] == val
    # other alert fields untouched
    for k, v in original["alert"].items():
        if k != "idle_anim":
            assert g["alert"][k] == v, k
    d = requests.get(f"{BASE}/api/overlay/data/alerts", params={"key": original["key"], "after": "9"}).json()
    assert d["config"]["idle_anim"] == val


# Invalid values -> 422, no change
@pytest.mark.parametrize("bad", ["spin", "", "PULSE", 5, None])
def test_idle_anim_invalid(original, bad):
    before = requests.get(f"{BASE}/api/admin/settings", headers=H).json()["alert"]["idle_anim"]
    r = requests.put(f"{BASE}/api/admin/settings", headers=H, json={"alert": {**original["alert"], "idle_anim": bad}})
    assert r.status_code == 422, (bad, r.status_code, r.text[:200])
    after = requests.get(f"{BASE}/api/admin/settings", headers=H).json()["alert"]["idle_anim"]
    assert after == before


# Omitting idle_anim in alert body defaults to "none"
def test_idle_anim_omitted_defaults_none(original):
    a = {k: v for k, v in original["alert"].items() if k != "idle_anim"}
    r = requests.put(f"{BASE}/api/admin/settings", headers=H, json={"alert": a})
    assert r.status_code == 200
    assert r.json()["alert"]["idle_anim"] == "none"


# Overlay page contains idle structure / css
def test_overlay_alert_page(original):
    r = requests.get(f"{BASE}/api/overlay/alert", params={"key": original["key"]})
    assert r.status_code == 200
    html = r.text
    assert '<div id="wrap"><div id="idle"><img id="aimg"' in html
    for kf in ["iFloat", "iPulse", "iShake", "iWiggle", "iBounce", "iSwing", "iGlow"]:
        assert f"@keyframes {kf}" in html
    assert "'i-' + c.idle_anim" in html


def test_unauth_put_rejected(original):
    r = requests.put(f"{BASE}/api/admin/settings", json={"alert": {**original["alert"], "idle_anim": "pulse"}})
    assert r.status_code in (401, 403)
