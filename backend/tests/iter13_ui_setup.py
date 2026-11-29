# Iteration 13 UI setup: create TEST_DEL_ tips (2 approved, 1 pending) and print admin token + ids
import json
import sys
from datetime import datetime, timedelta, timezone

import jwt
import requests
from dotenv import dotenv_values

BASE = dotenv_values("/app/frontend/.env")["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
SECRET = dotenv_values("/app/backend/.env")["JWT_SECRET"]
t = datetime.now(timezone.utc)
TOKEN = jwt.encode({"sub": "admin", "iat": t, "exp": t + timedelta(days=1)}, SECRET, algorithm="HS256")
H = {"Authorization": f"Bearer {TOKEN}"}

if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    for tid in sys.argv[2:]:
        print(tid, requests.delete(f"{BASE}/api/admin/tips/{tid}", headers=H).status_code)
    sys.exit()

out = {"token": TOKEN, "approved": [], "pending": []}
for i, (amt, kind) in enumerate([(1111, "approved"), (2222, "approved"), (3333, "pending")]):
    r = requests.post(f"{BASE}/api/public/tips", json={"name": f"TEST_DEL_UI{i}", "amount": amt, "message": "TEST_DEL ui"}).json()
    tid = r["tip"]["id"]
    requests.post(f"{BASE}/api/public/tips/{tid}/paid")
    if kind == "approved":
        requests.post(f"{BASE}/api/admin/tips/{tid}/approve", headers=H)
    out[kind].append(tid)
print(json.dumps(out))
