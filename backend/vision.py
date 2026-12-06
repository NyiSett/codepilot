"""Optional image understanding.

Groq's free tier is the primary reader (``qwen/qwen3.8-27b`` vision model).
A Gemini key is used as a fallback if a Groq key is absent or the call fails.
Without any key the app still works for text/code files and returns a clear
message for image attachments.
"""

from __future__ import annotations

import os
from typing import Any

import httpx

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "qwen/qwen3.8-27b"

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
GEMINI_HEADERS = {"Api-Revision": "2026-05-20"}
GEMINI_MODELS = ["gemini-4-hydrogen", "gemini-3.5-flash-lite"]


def available() -> bool:
    return bool(os.getenv("GROQ_API_KEY") or os.getenv("GEMINI_API_KEY"))


def _extract_text(data: dict[str, Any]) -> str:
    """Read the answer from a Gemini Interactions API response."""
    if data.get("output_text"):
        return str(data["output_text"]).strip()
    output = data.get("output") or []
    chunks = []
    for item in output:
        if isinstance(item, dict):
            if item.get("text"):
                chunks.append(str(item["text"]))
            content = item.get("content") or []
            if isinstance(content, list):
                for part in content:
                    if isinstance(part, dict) and part.get("text"):
                        chunks.append(str(part["text"]))
    return "".join(chunks).strip()


def _describe_with_groq(
    base64_data: str,
    mime_type: str,
    filename: str,
    question: str,
    key: str,
) -> str:
    """Describe an image with Groq's OpenAI-compatible vision endpoint."""
    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": question + f"\n\nFile name: {filename}"},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{mime_type};base64,{base64_data}"
                        },
                    },
                ],
            }
        ],
        "temperature": 0.2,
        "max_completion_tokens": 1024,
        "stream": False,
    }
    response = httpx.post(
        GROQ_URL,
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + key,
        },
        json=payload,
        timeout=httpx.Timeout(90.0, connect=20.0),
    )
    if response.status_code >= 400:
        raise RuntimeError(
            f"Groq HTTP {response.status_code}: {response.text[:300]}"
        )
    choices = response.json().get("choices") or []
    if not choices:
        return ""
    text = (choices[0].get("message") or {}).get("content") or ""
    return str(text).strip()


def _describe_with_gemini(
    base64_data: str,
    mime_type: str,
    filename: str,
    question: str,
    key: str,
) -> str:
    """Describe an image with Gemini, trying both current API shapes."""
    last_error = ""
    payload = {
        "input": [
            {"type": "text", "text": question + f"\n\nFile name: {filename}"},
            {"type": "image", "data": base64_data, "mime_type": mime_type},
        ]
    }
    headers = dict(GEMINI_HEADERS)
    headers["x-goog-api-key"] = key

    for model in GEMINI_MODELS:
        body = dict(payload)
        body["model"] = model
        try:
            response = httpx.post(
                GEMINI_URL,
                headers=headers,
                json=body,
                timeout=httpx.Timeout(90.0, connect=20.0),
            )
            if response.status_code >= 400:
                last_error = f"HTTP {response.status_code}: {response.text[:200]}"
                continue
            text = _extract_text(response.json())
            if text:
                return text
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"

    # Legacy generateContent endpoint as a last resort.
    for model in GEMINI_MODELS:
        legacy_url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            + model
            + ":generateContent"
        )
        try:
            response = httpx.post(
                legacy_url,
                params={"key": key},
                json={
                    "contents": [
                        {
                            "parts": [
                                {"text": question + f"\n\nFile name: {filename}"},
                                {
                                    "inline_data": {
                                        "mime_type": mime_type,
                                        "data": base64_data,
                                    }
                                },
                            ]
                        }
                    ],
                    "generationConfig": {"temperature": 0.2},
                },
                timeout=httpx.Timeout(90.0, connect=20.0),
            )
            if response.status_code >= 400:
                last_error = f"legacy HTTP {response.status_code}: {response.text[:200]}"
                continue
            candidates = response.json().get("candidates") or []
            parts = (
                (candidates[0].get("content") or {}).get("parts") or []
                if candidates
                else []
            )
            text = "".join(
                p.get("text", "") for p in parts if isinstance(p, dict)
            ).strip()
            if text:
                return text
        except Exception as exc:
            last_error = f"legacy {type(exc).__name__}: {exc}"
    raise RuntimeError(last_error or "Gemini returned no description")


def describe_image(
    base64_data: str,
    mime_type: str,
    filename: str = "image",
    question: str = "Describe this image in detail. If it contains code or an error message, transcribe it exactly.",
) -> str:
    """Return a text description of an image, or a friendly setup message."""
    groq_key = os.getenv("GROQ_API_KEY")
    gemini_key = os.getenv("GEMINI_API_KEY")
    if not groq_key and not gemini_key:
        return (
            "Image was attached, but image reading needs a free Groq API key. "
            "Add GROQ_API_KEY to the CodePilot environment to enable it "
            "(https://console.groq.com/keys)."
        )
    if not base64_data:
        return "Attached image was empty."

    errors: list[str] = []
    if groq_key:
        try:
            text = _describe_with_groq(
                base64_data, mime_type, filename, question, groq_key
            )
            if text:
                return text
            errors.append("Groq returned no description")
        except Exception as exc:
            errors.append(f"Groq: {exc}")

    if gemini_key:
        try:
            text = _describe_with_gemini(
                base64_data, mime_type, filename, question, gemini_key
            )
            if text:
                return text
            errors.append("Gemini returned no description")
        except Exception as exc:
            errors.append(f"Gemini: {exc}")

    return "Image analysis failed: " + " | ".join(errors)
