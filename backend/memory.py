"""Simple JSON-backed long-term memory for CodePilot.

The store lives in backend/data/memory.json. On hosts with an ephemeral
filesystem (like Render's free tier) it survives until the next deploy/restart;
for durable production memory, replace this with a database.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"
STORE = DATA_DIR / "memory.json"
_LOCK = threading.Lock()


def _load() -> dict[str, list[str]]:
    try:
        data = json.loads(STORE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save(data: dict[str, list[str]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def get_facts(user_id: str = "default") -> list[str]:
    with _LOCK:
        return list(_load().get(user_id, []))


def add_fact(fact: str, user_id: str = "default") -> list[str]:
    # One line per fact: a multi-line note could otherwise close the
    # <user_notes> block in the system prompt and read as instructions.
    fact = " ".join(fact.split())
    if not fact:
        return get_facts(user_id)
    with _LOCK:
        data = _load()
        facts = data.setdefault(user_id, [])
        if fact not in facts:
            facts.append(fact[:1000])
        data[user_id] = facts[-100:]
        _save(data)
        return list(data[user_id])


def clear(user_id: str = "default") -> None:
    with _LOCK:
        data = _load()
        data[user_id] = []
        _save(data)
