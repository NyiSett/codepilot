"""Composio Platform session for the single-user CodePilot server.

The SDK reads COMPOSIO_API_KEY from the environment (backend/.env.local). One
session is created lazily and reused for the lifetime of the server process,
which is appropriate for this single-password local tool. To use per-user
identities, replace the stable ID below with the application's authenticated
user ID.
"""

from __future__ import annotations

import os
from typing import Any

from composio import Composio

_client: Composio | None = None
_session: Any = None


def configured() -> bool:
    return bool(os.getenv("COMPOSIO_API_KEY"))


def user_id() -> str:
    return os.getenv("COMPOSIO_USER_ID", "codepilot-local")


def get_session() -> Any:
    """Return the reusable Composio session, creating it on first use."""
    global _client, _session
    if not configured():
        raise RuntimeError(
            "COMPOSIO_API_KEY is not set. Add the project key from "
            "dashboard.composio.dev → Settings → API keys to backend/.env.local."
        )
    if _session is None:
        _client = Composio()
        _session = _client.create(user_id=user_id())
    return _session


def reset_session() -> None:
    global _session
    _session = None
