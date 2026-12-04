"""MCP server exposing CodePilot's chat API as tools.

Used by DeepSeek Harness via ~/.dsh/cordis.patch.yml. It logs in with the
shared CodePilot password (read from backend/.env) and forwards prompts to the
local FastAPI server at http://127.0.0.1:8000.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

BACKEND = Path(__file__).resolve().parent / "backend"
load_dotenv(BACKEND / ".env")

BASE_URL = os.getenv("CODEPILOT_URL", "http://127.0.0.1:8000")
PASSWORD = os.getenv("CODEPILOT_PASSWORD", "")

server = MCPServer(name="codepilot", description="Free AI coding assistant (CodePilot)")


def _error(exc: Exception) -> str:
    return f"CodePilot MCP error: {type(exc).__name__}: {exc}"


@server.tool()
async def codepilot_status() -> str:
    """Check whether the local CodePilot server is running."""
    try:
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=10) as client:
            response = await client.get("/api/health")
            return f"CodePilot server OK: {response.status_code} {response.text.strip()}"
    except Exception as exc:
        return _error(exc)


@server.tool()
async def codepilot_models() -> str:
    """List available AI providers and models in CodePilot."""
    try:
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=15) as client:
            login = await client.post("/api/login", json={"password": PASSWORD})
            if login.status_code != 200:
                return f"CodePilot login failed: {login.status_code} {login.text[:200]}"
            response = await client.get("/api/providers")
            return json.dumps(response.json(), indent=2, ensure_ascii=False)
    except Exception as exc:
        return _error(exc)


@server.tool()
async def codepilot_chat(
    message: str,
    provider: str = "pollinations",
    model: str = "openai-fast",
    temperature: float = 0.3,
    context: str = "",
) -> str:
    """Ask CodePilot for coding help. Streams a full answer and returns it.

    Use context to paste code or an error message for the assistant to analyze.
    """
    try:
        if not PASSWORD:
            return "CodePilot MCP error: CODEPILOT_PASSWORD is not set in backend/.env"

        content = message
        if context.strip():
            content += "\n\n---\n**Context:**\n```\n" + context + "\n```"

        payload = {
            "messages": [{"role": "user", "content": content}],
            "provider": provider,
            "model": model,
            "temperature": temperature,
            "systemPrompt": (
                "You are a precise, expert coding assistant. Give complete code "
                "in fenced blocks with the language label and explain it briefly."
            ),
        }

        async with httpx.AsyncClient(base_url=BASE_URL, timeout=180) as client:
            login = await client.post("/api/login", json={"password": PASSWORD})
            if login.status_code != 200:
                return f"CodePilot login failed: {login.status_code} {login.text[:200]}"

            answer: list[str] = []
            async with client.stream("POST", "/api/chat", json=payload) as response:
                if response.status_code != 200:
                    return f"CodePilot chat failed: {response.status_code} {(await response.aread()).decode(errors='replace')[:300]}"
                async for line in response.aiter_lines():
                    line = line.strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        event = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    if event.get("type") == "delta":
                        answer.append(event.get("text", ""))
                    elif event.get("type") == "error":
                        answer.append("\n\n[Error] " + event.get("message", ""))

            return "".join(answer).strip() or "(CodePilot returned no answer)"
    except Exception as exc:
        return _error(exc)


if __name__ == "__main__":
    # stdio by default (VS Code, DeepSeek Harness). Set
    # CODEPILOT_MCP_TRANSPORT=streamable-http to serve a URL for clients like
    # Gemini Desktop that ask for an MCP server URL.
    transport = os.getenv("CODEPILOT_MCP_TRANSPORT", "stdio")
    host = os.getenv("CODEPILOT_MCP_HOST", "127.0.0.1")
    port = int(os.getenv("CODEPILOT_MCP_PORT", "8001"))
    if transport == "streamable-http":
        server.run(transport="streamable-http", host=host, port=port)
    elif transport == "sse":
        server.run(transport="sse", host=host, port=port)
    else:
        server.run(transport="stdio")

