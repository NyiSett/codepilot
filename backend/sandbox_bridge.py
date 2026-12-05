"""Optional local bridge: lets a remote CodePilot run commands in an OpenShell sandbox.

Run on the Windows machine that has the `openshell-devbox` SSH alias configured:

    $env:SANDBOX_BRIDGE_TOKEN = "a-long-random-token"
    uvicorn sandbox_bridge:app --host 127.0.0.1 --port 8010

Expose it publicly only through an authenticated tunnel (e.g. Cloudflare Tunnel
with Cloudflare Access) and set SANDBOX_BRIDGE_URL / SANDBOX_BRIDGE_TOKEN in the
Render service environment.
"""

from __future__ import annotations

import os
import subprocess

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

TOKEN = os.getenv("SANDBOX_BRIDGE_TOKEN", "")
HOST = os.getenv("SANDBOX_HOST", "openshell-devbox")

app = FastAPI(title="CodePilot Sandbox Bridge")


class Command(BaseModel):
    command: str


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/exec")
def exec_command(payload: Command, authorization: str | None = Header(None)):
    if TOKEN and authorization != "Bearer " + TOKEN:
        raise HTTPException(status_code=401, detail="Unauthorized")
    command = payload.command.strip()
    if not command:
        raise HTTPException(status_code=400, detail="command is required")
    if len(command) > 4000:
        raise HTTPException(status_code=400, detail="command too long")
    try:
        result = subprocess.run(
            ["ssh", HOST, command],
            capture_output=True,
            text=True,
            timeout=120,
        )
    except subprocess.TimeoutExpired:
        return {"stdout": "", "stderr": "Timed out after 120s", "returncode": -1}
    return {
        "stdout": result.stdout[:12000],
        "stderr": result.stderr[:4000],
        "returncode": result.returncode,
    }
