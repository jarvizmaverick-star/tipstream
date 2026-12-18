# Iteration 17 UI setup/cleanup: content with thumbnail + pending content purchase + pending tip. Usage: python iter17_ui_setup.py [setup|cleanup]
import json
import os
import sys

import requests

sys.path.insert(0, os.path.dirname(__file__))
from test_iter10_native_multipart import BASE_URL, H, GIF, build_multipart  # noqa: E402

STATE = "/tmp/i17.json"

if sys.argv[1] == "setup":
    body, b = build_multipart("file", "TEST_i17_ui.gif", "image/gif", GIF)
    mid = requests.post(f"{BASE_URL}/api/admin/media", data=body, headers={**H, "Content-Type": f"multipart/form-data; boundary={b}"}).json()["id"]
    c = requests.post(f"{BASE_URL}/api/admin/contents", headers=H, json={
        "title": "TEST_i17 UI Konten", "caption": "cap", "description": "d", "price": 20000,
        "drive_link": "https://drive.google.com/drive/folders/TEST_I17UI", "active": True, "thumbnail_id": mid}).json()
    t1 = requests.post(f"{BASE_URL}/api/public/contents/{c['id']}/buy", json={"name": "TEST_i17Buyer", "email": " TEST_i17@Gmail.com "}).json()["tip"]
    requests.post(f"{BASE_URL}/api/public/tips/{t1['id']}/paid")
    t2 = requests.post(f"{BASE_URL}/api/public/tips", json={"name": "TEST_i17Tipper", "amount": 5000, "message": "TEST_hi"}).json()["tip"]
    requests.post(f"{BASE_URL}/api/public/tips/{t2['id']}/paid")
    st = {"media": mid, "content": c["id"], "ctip": t1["id"], "ttip": t2["id"], "ctip_code": t1["unique_code"]}
    json.dump(st, open(STATE, "w"))
    print(st)
else:
    st = json.load(open(STATE))
    for t in (st["ctip"], st["ttip"]):
        print("tip", requests.delete(f"{BASE_URL}/api/admin/tips/{t}", headers=H).status_code)
    print("content", requests.delete(f"{BASE_URL}/api/admin/contents/{st['content']}", headers=H).status_code)
    print("media", requests.delete(f"{BASE_URL}/api/admin/media/{st['media']}", headers=H).status_code)
