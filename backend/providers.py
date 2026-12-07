"""Adapters for free AI inference providers.

All providers expose the same async generator interface so the API layer does
not need to know which one is in use.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
from typing import Any, AsyncGenerator

import httpx


def _free_limit_delay(message: str) -> int | None:
    """Return seconds to wait when a free provider reports a rate limit."""
    match = re.search(r"Retry after\s+(\d+)s", message, re.I)
    return int(match.group(1)) + 1 if match else None

# Every entry describes one provider. "format" selects the streaming parser.
PROVIDERS: dict[str, dict[str, Any]] = {
    "pollinations": {
        "label": "Pollinations — free, no API key",
        "base_url": "https://text.pollinations.ai/openai/v1",
        # Pollinations' free (anonymous) tier currently exposes only this model.
        # The model field in the UI accepts custom values too, so new models
        # can be used without a code change.
        "models": ["openai-fast", "openai"],
        "default_model": "openai-fast",
        # The anonymous tier works with no key (100 replies/day per IP). A free
        # key from https://enter.pollinations.ai lifts that cap, so the key is
        # optional rather than required.
        "key_env": "POLLINATIONS_API_KEY",
        "key_optional": True,
        "format": "openai",
    },
    "groq": {
        "label": "Groq — free tier, free API key",
        "base_url": "https://api.groq.com/openai/v1",
        "models": [
            "llama-3.1-8b-instant",
            "llama-3.3-70b-versatile",
            "openai/gpt-oss-20b",
            "openai/gpt-oss-120b",
        ],
        "default_model": "llama-3.1-8b-instant",
        "key_env": "GROQ_API_KEY",
        "format": "openai",
    },
    "gemini": {
        "label": "Google Gemini — free tier, free API key",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "models": ["gemini-4-hydrogen", "gemini-3.5-flash-lite"],
        "default_model": "gemini-4-hydrogen",
        "key_env": "GEMINI_API_KEY",
        "format": "gemini",
    },
    "ollama": {
        "label": "Ollama — local, fully free",
        "base_url": os.getenv("OLLAMA_HOST", "http://localhost:11434"),
        "models": ["llama3.2", "qwen2.5-coder", "codellama", "deepseek-coder-v2"],
        "default_model": "llama3.2",
        "key_env": None,
        "format": "ollama",
    },
}


async def _check(resp: httpx.Response) -> None:
    """Raise a readable error for a non-2xx upstream response."""
    if resp.status_code >= 400:
        # In a streaming context the body is not loaded yet; reading `resp.text`
        # directly raises ResponseNotRead, so consume it explicitly first.
        await resp.aread()
        body = resp.text[:600]
        if "FREE_LIMIT" in body:
            raise RuntimeError(
                "Pollinations' anonymous free tier is out of replies for this "
                "server IP (100 replies/day, resets at 00:00 UTC). Add a free "
                "key from https://enter.pollinations.ai and set "
                "POLLINATIONS_API_KEY on the server to remove the cap, or switch "
                "provider in the sidebar."
            )
        raise RuntimeError(f"Upstream returned HTTP {resp.status_code}: {body}")


async def _stream_openai(
    cfg: dict[str, Any],
    messages: list[dict[str, str]],
    model: str,
    api_key: str | None,
    temperature: float,
) -> AsyncGenerator[dict[str, str], None]:
    """OpenAI-compatible SSE (used by Pollinations and Groq)."""
    url = cfg["base_url"].rstrip("/") + "/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "stream": True,
    }

    for attempt in range(4):
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(180.0, connect=20.0)) as client:
                async with client.stream("POST", url, headers=headers, json=payload) as resp:
                    await _check(resp)
                    async for line in resp.aiter_lines():
                        line = line.strip()
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            obj = json.loads(data)
                        except json.JSONDecodeError:
                            continue
                        choices = obj.get("choices") or []
                        if not choices:
                            continue
                        text = (choices[0].get("delta") or {}).get("content")
                        if text:
                            yield {"type": "delta", "text": text}
            return
        except (RuntimeError, httpx.HTTPError) as exc:
            delay = _free_limit_delay(str(exc))
            if delay is None and isinstance(exc, httpx.RemoteProtocolError):
                delay = 5 * (attempt + 1)
            if delay and attempt < 3:
                await asyncio.sleep(delay)
                continue
            raise


async def call_openai(
    cfg: dict[str, Any],
    messages: list[dict[str, Any]],
    model: str,
    api_key: str | None,
    temperature: float,
    tools: list[dict[str, Any]] | None = None,
    tool_choice: str = "auto",
) -> dict[str, Any]:
    """Non-streaming OpenAI-compatible call, used for the tool-decision step."""
    url = cfg["base_url"].rstrip("/") + "/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "stream": False,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = tool_choice

    for attempt in range(4):
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(180.0, connect=20.0)) as client:
                response = await client.post(url, headers=headers, json=payload)
                await _check(response)
                return response.json()
        except (RuntimeError, httpx.HTTPError) as exc:
            delay = _free_limit_delay(str(exc))
            if delay is None and isinstance(exc, httpx.RemoteProtocolError):
                delay = 5 * (attempt + 1)
            if delay and attempt < 3:
                await asyncio.sleep(delay)
                continue
            raise


async def _stream_ollama(
    cfg: dict[str, Any],
    messages: list[dict[str, str]],
    model: str,
    temperature: float,
) -> AsyncGenerator[dict[str, str], None]:
    """Ollama's newline-delimited JSON chat stream."""
    url = cfg["base_url"].rstrip("/") + "/api/chat"
    payload = {
        "model": model,
        "messages": messages,
        "stream": True,
        "options": {"temperature": temperature},
    }

    async with httpx.AsyncClient(timeout=httpx.Timeout(300.0, connect=20.0)) as client:
        async with client.stream("POST", url, json=payload) as resp:
            await _check(resp)
            async for line in resp.aiter_lines():
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                text = (obj.get("message") or {}).get("content")
                if text:
                    yield {"type": "delta", "text": text}


async def _stream_gemini(
    cfg: dict[str, Any],
    messages: list[dict[str, str]],
    model: str,
    api_key: str,
    temperature: float,
) -> AsyncGenerator[dict[str, str], None]:
    """Gemini streamGenerateContent SSE endpoint."""
    url = (
        f"{cfg['base_url'].rstrip('/')}/models/{model}:streamGenerateContent"
        f"?alt=sse&key={api_key}"
    )
    contents: list[dict[str, Any]] = []
    system_parts: list[str] = []
    for msg in messages:
        if msg["role"] == "system":
            system_parts.append(msg["content"])
            continue
        contents.append(
            {
                "role": "model" if msg["role"] == "assistant" else "user",
                "parts": [{"text": msg["content"]}],
            }
        )
    payload: dict[str, Any] = {
        "contents": contents,
        "generationConfig": {"temperature": temperature},
    }
    if system_parts:
        payload["systemInstruction"] = {"parts": [{"text": "\n".join(system_parts)}]}

    async with httpx.AsyncClient(timeout=httpx.Timeout(180.0, connect=20.0)) as client:
        async with client.stream("POST", url, json=payload) as resp:
            await _check(resp)
            async for line in resp.aiter_lines():
                line = line.strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if not data:
                    continue
                try:
                    obj = json.loads(data)
                except json.JSONDecodeError:
                    continue
                candidates = obj.get("candidates") or []
                if not candidates:
                    continue
                parts = (candidates[0].get("content") or {}).get("parts") or []
                if parts and parts[0].get("text"):
                    yield {"type": "delta", "text": parts[0]["text"]}


async def stream_chat(
    cfg: dict[str, Any],
    messages: list[dict[str, str]],
    model: str,
    api_key: str | None,
    temperature: float,
) -> AsyncGenerator[dict[str, str], None]:
    """Dispatch to the right provider parser."""
    fmt = cfg["format"]
    if fmt == "openai":
        async for ev in _stream_openai(cfg, messages, model, api_key, temperature):
            yield ev
    elif fmt == "ollama":
        async for ev in _stream_ollama(cfg, messages, model, temperature):
            yield ev
    elif fmt == "gemini":
        if not api_key:
            raise RuntimeError("A Gemini API key is required.")
        async for ev in _stream_gemini(cfg, messages, model, api_key, temperature):
            yield ev
    else:
        raise RuntimeError(f"Unsupported provider format: {fmt}")
