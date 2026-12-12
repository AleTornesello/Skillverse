"""Random session tokens and HMAC-signed values (standard library only)."""

import base64
import hashlib
import hmac
import json
import secrets
from typing import Any


def new_session_token() -> str:
    """A random token for the session cookie. Only its hash is stored."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _signature(payload: str, secret: str) -> str:
    digest = hmac.new(secret.encode("utf-8"), payload.encode("ascii"), hashlib.sha256).digest()
    return _b64encode(digest)


def sign(data: dict[str, Any], secret: str) -> str:
    """Encode `data` as `<payload>.<signature>`; readable by the client, but not forgeable."""
    payload = _b64encode(json.dumps(data, separators=(",", ":")).encode("utf-8"))
    return f"{payload}.{_signature(payload, secret)}"


def unsign(value: str, secret: str) -> dict[str, Any] | None:
    """The data signed by `sign`, or None when the value was altered or is malformed."""
    payload, _, signature = value.partition(".")
    if not signature or not hmac.compare_digest(signature, _signature(payload, secret)):
        return None
    try:
        data = json.loads(_b64decode(payload))
    except ValueError:
        return None
    return data if isinstance(data, dict) else None
