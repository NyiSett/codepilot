"""Minimal cookie-based password gate for the local CodePilot server.

Configuration (in backend/.env):
    CODEPILOT_PASSWORD  - the password users must enter
    CODEPILOT_SECRET    - random secret used to sign session cookies

The session cookie is an HMAC-signed expiry token. There is no user database:
one shared password protects this single-user local tool.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time

COOKIE_NAME = "codepilot_session"
SESSION_TTL = 7 * 24 * 60 * 60  # 7 days


def _secret() -> bytes:
    value = os.getenv("CODEPILOT_SECRET")
    if not value:
        raise RuntimeError("CODEPILOT_SECRET is not set in backend/.env")
    return value.encode()


def _password() -> str:
    value = os.getenv("CODEPILOT_PASSWORD")
    if not value:
        raise RuntimeError("CODEPILOT_PASSWORD is not set in backend/.env")
    return value


REQUIRED_ENV = ("CODEPILOT_PASSWORD", "CODEPILOT_SECRET")


def validate_config() -> None:
    """Fail at startup with one clear message instead of a 500 on first login."""
    missing = [name for name in REQUIRED_ENV if not os.getenv(name)]
    if missing:
        raise RuntimeError(
            "Missing required environment variable(s): " + ", ".join(missing)
            + ". Set them in backend/.env (copy .env.example) and restart the server."
        )


def password_matches(candidate: str) -> bool:
    return hmac.compare_digest(candidate, _password())


def make_token() -> str:
    payload = json.dumps({"exp": int(time.time()) + SESSION_TTL}, separators=(",", ":"))
    body = base64.urlsafe_b64encode(payload.encode()).decode().rstrip("=")
    signature = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()
    return body + "." + signature


def token_is_valid(token: str | None) -> bool:
    if not token or "." not in token:
        return False
    body, signature = token.rsplit(".", 1)
    expected = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return False
    try:
        padded = body + "=" * (-len(body) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded))
        return float(data.get("exp", 0)) > time.time()
    except (ValueError, TypeError, json.JSONDecodeError):
        return False
