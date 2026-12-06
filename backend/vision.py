"""Optional image understanding via the current Gemini Interactions API.

GEMINI_API_KEY is optional: without it the app still works for text/code files
and returns a clear message for image attachments.
"""

from __future__ import annotations

import os
from typing import Any

import httpx

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
HEADERS = {"Api-Revision": "2026-05-20"}
MODELS = ["gemini-4-hydrogen", "gemini-3.5-flash-lite"]


def available() -> bool:
    return bool(os.getenv("GEMINI_API_KEY"))


def _extract_text(data: dict[str, Any]) -> str:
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
            "Add GEMINI_API_KEY to the CodePilot environment to enable it."
        )
    if not base64_data:
        return "Attached image was empty."

    payload = {
        "input": [
            {"type": "text", "text": question + f"\n\nFile name: {filename}"},
            {"type": "image", "data": base64_data, "mime_type": mime_type},
        ]
    }
    headers = dict(HEADERS)
    headers["x-goog-api-key"] = key

    last_error = ""
    for model in MODELS:
        body = dict(payload)
        body["model"] = model
        try:
            response = httpx.post(
                URL,
                headers=headers,
                json=body,
                timeout=httpx.Timeout(90.0, connect=20.0),
            )
            if response.status_code >= 400:
                last_error = f"HTTP {response.status_code}: {response.text[:200]}"
                continue
            text = _extract_text(response.json())
            return text or "(No description returned)"
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
    # Fallback: the legacy generateContent endpoint still serves current models.
    for model in MODELS:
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
                                {"inline_data": {"mime_type": mime_type, "data": base64_data}},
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
            data = response.json()
            candidates = data.get("candidates") or []
            parts = (candidates[0].get("content") or {}).get("parts") or [] if candidates else []
            text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
            if text:
                return text
        except Exception as exc:
            last_error = f"legacy {type(exc).__name__}: {exc}"
    return "Image analysis failed: " + last_error
