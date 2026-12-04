"""Scheduled task store and a lightweight in-process scheduler.

Tasks are stored in backend/data/tasks.json. The scheduler runs while the
server process is alive; hosts that sleep their free tier will pause tasks
until the next request wakes the service.
"""

from __future__ import annotations

import asyncio
import json
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Awaitable, Callable

DATA_DIR = Path(__file__).resolve().parent / "data"
STORE = DATA_DIR / "tasks.json"
_LOCK = threading.Lock()


def _load() -> list[dict[str, Any]]:
    try:
        data = json.loads(STORE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def _save(tasks: list[dict[str, Any]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")


def list_tasks() -> list[dict[str, Any]]:
    with _LOCK:
        return _load()


def add_task(prompt: str, interval_seconds: int) -> dict[str, Any]:
    prompt = prompt.strip()
    if not prompt:
        raise ValueError("prompt is required")
    interval = max(60, min(int(interval_seconds), 86400))
    now = time.time()
    task = {
        "id": uuid.uuid4().hex[:10],
        "prompt": prompt[:2000],
        "interval_seconds": interval,
        "next_run": now + interval,
        "last_run": None,
        "last_result": "",
    }
    with _LOCK:
        tasks = _load()
        tasks.append(task)
        _save(tasks)
    return task


def delete_task(task_id: str) -> bool:
    with _LOCK:
        tasks = _load()
        remaining = [t for t in tasks if t.get("id") != task_id]
        if len(remaining) == len(tasks):
            return False
        _save(remaining)
        return True


def _due() -> list[dict[str, Any]]:
    now = time.time()
    with _LOCK:
        tasks = _load()
        due = []
        for task in tasks:
            if float(task.get("next_run", 0)) <= now:
                task["next_run"] = now + int(task.get("interval_seconds", 3600))
                task["last_run"] = now
                due.append(task)
        if due:
            _save(tasks)
    return due


def _record(task_id: str, result: str) -> None:
    with _LOCK:
        tasks = _load()
        for task in tasks:
            if task.get("id") == task_id:
                task["last_result"] = result[:4000]
        _save(tasks)


async def scheduler(
    run: Callable[[str], Awaitable[str]], tick_seconds: int = 30
) -> None:
    """Check due tasks periodically and store each run's result."""
    while True:
        await asyncio.sleep(tick_seconds)
        for task in _due():
            try:
                result = await run(task["prompt"])
                _record(task["id"], result)
            except Exception as exc:
                _record(task["id"], f"error: {type(exc).__name__}: {exc}")
