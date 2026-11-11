"""Primitif keamanan: OTP, handoff, token sesi, masking (TASK-273)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from datetime import datetime, timezone


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def parse_iso(value: str) -> datetime:
    return datetime.fromisoformat(value)


def generate_code(digits: int = 6) -> str:
    return f"{secrets.randbelow(10 ** digits):0{digits}d}"


def hash_secret(value: str, secret: str) -> str:
    return hmac.new(secret.encode(), value.encode(), hashlib.sha256).hexdigest()


def verify_secret(value: str, expected_hash: str, secret: str) -> bool:
    return hmac.compare_digest(hash_secret(value, secret), expected_hash)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64url(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def sign_token(payload: dict, secret: str) -> str:
    body = _b64url(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode())
    sig = _b64url(hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify_token(token: str, secret: str) -> dict | None:
    try:
        body, sig = token.split(".", 1)
        expected = _b64url(hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expected):
            return None
        return json.loads(_unb64url(body))
    except Exception:
        return None


def mask_phone(phone: str) -> str:
    digits = "".join(c for c in str(phone or "") if c.isdigit() or c == "+")
    if len(digits) <= 7:
        return "***"
    return f"{digits[:4]}***{digits[-3:]}"


def mask_nip(nip: str) -> str:
    clean = "".join(c for c in str(nip or "") if c.isdigit())
    if len(clean) <= 7:
        return "***"
    return f"{clean[:4]}***{clean[-3:]}"
