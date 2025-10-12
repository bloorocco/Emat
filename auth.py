import os
import json
import hmac
import hashlib
import base64
from typing import Optional, Dict, Any

SECRET_KEY = os.environ.get("EMAT_SECRET_KEY", "replace-this-with-a-secure-secret")


def _b64encode(obj: Dict[str, Any]) -> str:
    raw = json.dumps(obj, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64decode(s: str) -> Optional[Dict[str, Any]]:
    try:
        pad = "=" * (-len(s) % 4)
        raw = base64.urlsafe_b64decode(s + pad)
        return json.loads(raw.decode("utf-8"))
    except Exception:
        return None


def _sign(payload_b64: str) -> str:
    return hmac.new(SECRET_KEY.encode("utf-8"), payload_b64.encode("utf-8"), hashlib.sha256).hexdigest()


import time


def make_token(obj: Dict[str, Any], expires_in: int = 60 * 60 * 8) -> str:
    # add expiry claim (unix timestamp)
    payload = dict(obj)
    payload.setdefault("exp", int(time.time()) + int(expires_in))
    payload_b64 = _b64encode(payload)
    sig = _sign(payload_b64)
    return f"{payload_b64}.{sig}"


def verify_token(token: str) -> Optional[Dict[str, Any]]:
    try:
        payload_b64, sig = token.rsplit(".", 1)
    except Exception:
        return None
    if not hmac.compare_digest(_sign(payload_b64), sig):
        return None
    payload = _b64decode(payload_b64)
    if not payload:
        return None
    # check expiry
    exp = payload.get("exp")
    if exp and isinstance(exp, (int, float)):
        try:
            if time.time() > float(exp):
                return None
        except Exception:
            return None
    return payload
