"""Pending tool-approval requests.

A tool that can change the user's machine (EXEC_IN_SANDBOX) is never executed
straight from a model's tool call. The streaming chat response emits a
`tool_confirm` event, then waits here until the person in the browser answers
`POST /api/tool/confirm`. No answer — or a closed connection — means "no".
"""

from __future__ import annotations

import asyncio
import uuid

# How long the chat stream waits for the answer, and how often it sends an SSE
# keep-alive comment while waiting so a proxy does not cut the silent stream.
WAIT_SECONDS = 180.0
PING_SECONDS = 15.0

_pending: dict[str, asyncio.Future[bool]] = {}


def open_request() -> tuple[str, asyncio.Future[bool]]:
    """Register a pending request and return its id plus the future to await."""
    request_id = uuid.uuid4().hex
    future: asyncio.Future[bool] = asyncio.get_running_loop().create_future()
    _pending[request_id] = future
    return request_id, future


def resolve(request_id: str, approve: bool) -> bool:
    """Answer a pending request. False when the id is unknown or already done."""
    future = _pending.get(request_id)
    if future is None or future.done():
        return False
    future.set_result(approve)
    return True


def discard(request_id: str) -> None:
    _pending.pop(request_id, None)


async def wait_for_decision(
    request_id: str, future: asyncio.Future[bool], timeout: float
) -> bool | None:
    """True approved, False denied, None still waiting after `timeout`."""
    done, _ = await asyncio.wait({future}, timeout=timeout)
    if future in done:
        discard(request_id)
        return bool(future.result())
    return None
