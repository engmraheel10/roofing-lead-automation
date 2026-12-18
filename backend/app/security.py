import base64
import hashlib
import hmac

from app.config import get_settings


def _sign(payload: str) -> str:
    secret = get_settings().secret_key.encode("utf-8")
    digest = hmac.new(secret, payload.encode("utf-8"), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def create_status_token(lead_id: str, action_status: str) -> str:
    payload = f"{lead_id}:{action_status}"
    return _sign(payload)


def verify_status_token(lead_id: str, action_status: str, token: str) -> bool:
    expected = create_status_token(lead_id, action_status)
    return hmac.compare_digest(expected, token or "")
