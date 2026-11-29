# Iteration 10 UI helper: upload TEST_ GIF + WAV via native multipart format, print ids + token. `cleanup <ids>` deletes them.
import os, sys, json
sys.path.insert(0, os.path.dirname(__file__))
import requests
from test_iter10_native_multipart import BASE_URL, H, GIF, WAV, post_native, _token

if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    for mid in sys.argv[2:]:
        print(mid, requests.delete(f"{BASE_URL}/api/admin/media/{mid}", headers=H, timeout=30).status_code)
    requests.put(f"{BASE_URL}/api/admin/settings", headers=H, timeout=30,
                 json={"alert": {**requests.get(f"{BASE_URL}/api/admin/settings", headers=H).json()["alert"],
                                 "image_id": "", "sound_id": "", "sound_source": "preset"}})
    print(json.dumps({k: requests.get(f"{BASE_URL}/api/admin/settings", headers=H).json()["alert"][k] for k in ("image_id", "sound_id", "sound_source")}))
else:
    img = post_native("/api/admin/media", "file", "TEST_ui_alert.gif", "image/gif", GIF).json()
    snd = post_native("/api/admin/media", "file", "TEST_ui_sound.wav", "audio/wav", WAV).json()
    print(json.dumps({"img": img["id"], "snd": snd["id"], "token": _token(), "url": BASE_URL}))
