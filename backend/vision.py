"""Optional image understanding via the free Gemini API.

GEMINI_API_KEY is optional: without it the app still works for text/code files
and returns a clear message for image attachments.
"""

from __future__ import annotations

import os

import httpx

MODEL = "gemini-2.0-flash"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"


def available() -> bool:
    return bool(os.getenv("GEMINI_API_KEY"))


def describe_image(
    base64_data: str,
    mime_type: str,
    filename: str = "image",
    question: str = "Describe this image in detail. If it contains code or an error message, transcribe it exactly.",
) -> str:
    """Return a text description of an image, or a friendly setup message."""
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        return (
            "Image was attached, but image reading needs a free Gemini API key. "
            "Add GEMINI_API_KEY to backend/.env.local (and to Render env vars) "
            "to enable it."
        )
    if not base64_data:
        return "Attached image was empty."

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": question + f"\n\nFile name: {filename}"},
                    {"inline_data": {"mime_type": mime_type, "data": base64_data}},
                ]
            }
        ],
        "generationConfig": {"temperature": 0.2},
    }
    try:
        response = httpx.post(
            URL,
            params={"key": key},
            json=payload,
            timeout=httpx.Timeout(90.0, connect=20.0),
        )
        if response.status_code >= 400:
            return f"Image analysis failed: HTTP {response.status_code} {response.text[:200]}"
        data = response.json()
        parts = (data.get("candidates") or [{}])[0].get("content", {}).get("parts") or []
        text = "".join(part.get("text", "") for part in parts)
        return text.strip() or "(No description returned)"
    except Exception as exc:
        return f"Image analysis error: {type(exc).__name__}: {exc}"
