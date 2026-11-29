"""Emergent Managed Object Storage helpers (sync; call via run_in_threadpool)."""
import logging
import os

import requests

STORAGE_BASE = (os.environ.get("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com"
STORAGE_URL = STORAGE_BASE.rstrip("/") + "/objstore/api/v1/storage"
EMERGENT_KEY = os.environ.get("EMERGENT_LLM_KEY")
APP_NAME = "tipstream"
storage_key: str | None = None
log = logging.getLogger("storage")


def init_storage() -> str:
    global storage_key
    if storage_key:
        return storage_key
    resp = requests.post(f"{STORAGE_URL}/init", json={"emergent_key": EMERGENT_KEY}, timeout=30)
    resp.raise_for_status()
    storage_key = resp.json()["storage_key"]
    return storage_key


def _call(method: str, path: str, **kw) -> requests.Response:
    global storage_key
    extra = kw.pop("headers", {})
    for attempt in range(2):
        key = init_storage()
        headers = {"X-Storage-Key": key, **extra}
        resp = requests.request(method, f"{STORAGE_URL}/objects/{path}", headers=headers, **kw)
        if resp.status_code == 503 and attempt == 0:
            storage_key = None
            continue
        resp.raise_for_status()
        return resp
    raise RuntimeError("storage unavailable")


def put_object(path: str, data: bytes, content_type: str) -> dict:
    return _call("PUT", path, headers={"Content-Type": content_type}, data=data, timeout=120).json()


def get_object(path: str) -> tuple[bytes, str]:
    resp = _call("GET", path, timeout=60)
    return resp.content, resp.headers.get("Content-Type", "application/octet-stream")
