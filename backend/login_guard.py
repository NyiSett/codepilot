"""In-memory brute-force guard for the shared-password login.

One password protects the whole app, so unlimited guesses are the cheapest way
in. Failures are counted per client address inside a rolling window; once the
limit is reached the caller is told how long to wait. State lives in this
process only, which matches this single-user tool's design.
"""

from __future__ import annotations

import threading
import time

WINDOW_SECONDS = 15 * 60
MAX_FAILURES = 5

_LOCK = threading.Lock()
_FAILURES: dict[str, list[float]] = {}


def _recent(key: str, now: float) -> list[float]:
    return [t for t in _FAILURES.get(key, ()) if now - t < WINDOW_SECONDS]


def blocked_for(key: str) -> int:
    """Seconds the caller must wait, or 0 when it may try the password."""
    now = time.time()
    with _LOCK:
        hits = _recent(key, now)
        if not hits:
            _FAILURES.pop(key, None)
            return 0
        _FAILURES[key] = hits
        if len(hits) < MAX_FAILURES:
            return 0
        return max(1, int(WINDOW_SECONDS - (now - hits[0])) + 1)


def record_failure(key: str) -> None:
    now = time.time()
    with _LOCK:
        if len(_FAILURES) > 512:
            for stale in [k for k in _FAILURES if not _recent(k, now)]:
                _FAILURES.pop(stale, None)
        _FAILURES[key] = _recent(key, now) + [now]


def reset(key: str) -> None:
    with _LOCK:
        _FAILURES.pop(key, None)
