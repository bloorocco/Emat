import hmac, hashlib, base64, json
from typing import Optional, Dict, Any

# Simple signed token helpers (HMAC-SHA256). Good for dev/demo only.
SECRET_KEY = b"dev-secret-emat-2025"
COOKIE_NAME = "emat_token"

def sign_token(data: Dict[str, Any]) -> str:
    payload = base64.urlsafe_b64encode(json.dumps(data, separators=(",",":"), ensure_ascii=False).encode()).decode()
    sig = hmac.new(SECRET_KEY, payload.encode(), hashlib.sha256).digest()
    sig_b64 = base64.urlsafe_b64encode(sig).decode()
    return f"{payload}.{sig_b64}"

def verify_token(token: str) -> Optional[Dict[str, Any]]:
    try:
        payload_b64, sig_b64 = token.split(".")
        expected = hmac.new(SECRET_KEY, payload_b64.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(base64.urlsafe_b64encode(expected).decode(), sig_b64):
            return None
        payload = base64.urlsafe_b64decode(payload_b64.encode()).decode()
        return json.loads(payload)
    except Exception:
        return None

from fastapi import Request

def user_from_request(request: Request) -> Optional[Dict[str, Any]]:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    return verify_token(token)
