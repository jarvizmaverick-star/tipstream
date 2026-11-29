# Helper for iteration 8 UI tests: upload TEST_ media / set alert / cleanup. usage: python iter8_setup.py up|cleanup <ids...>
import io, os, sys, json
from datetime import datetime, timedelta, timezone
import jwt, requests
ENV = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
FE = dict(l.strip().split("=", 1) for l in open("/app/frontend/.env") if "=" in l)
B = FE["EXPO_PUBLIC_BACKEND_URL"].strip('"').rstrip("/")
t = datetime.now(timezone.utc)
TOK = jwt.encode({"sub": "admin", "iat": t, "exp": t + timedelta(hours=6)}, ENV["JWT_SECRET"].strip('"'), algorithm="HS256")
H = {"Authorization": f"Bearer {TOK}"}
if sys.argv[1] == "up":
    img = requests.post(f"{B}/api/admin/media", headers=H, files={"file": ("TEST_ui.png", open("/app/tests/sample_qris.png", "rb").read())}).json()
    aud = requests.post(f"{B}/api/admin/media", headers=H, files={"file": ("TEST_ui.wav", open("/app/backend/sounds/coin.wav", "rb").read())}).json()
    s = requests.get(f"{B}/api/admin/settings", headers=H).json()
    a = s["alert"]; a.update(image_id=img["id"], image_size=200, sound_source="custom", sound_id=aud["id"])
    requests.put(f"{B}/api/admin/settings", headers=H, json={"alert": a}).raise_for_status()
    print(json.dumps({"token": TOK, "img": img["id"], "aud": aud["id"], "key": s["overlay_key"], "base": B}))
elif sys.argv[1] == "token":
    print(TOK)
else:
    for mid in sys.argv[2:]:
        print(mid, requests.delete(f"{B}/api/admin/media/{mid}", headers=H).status_code)
    s = requests.get(f"{B}/api/admin/settings", headers=H).json()
    a = s["alert"]; a.update(image_id="", image_size=160, sound_source="preset", sound_preset="milky", sound_id="", volume=0.8, sound=True)
    print(requests.put(f"{B}/api/admin/settings", headers=H, json={"alert": a}).status_code)
