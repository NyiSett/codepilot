"""Tool definitions exposed to the chat model and executed through Composio.

Start small: two read-only GitHub tools. New tools can be added by extending
TOOL_DEFINITIONS with an OpenAI-compatible function schema.
"""

from __future__ import annotations

import json
from typing import Any

from composio_integration import get_session

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "GITHUB_GET_THE_AUTHENTICATED_USER",
            "description": (
                "Get the authenticated GitHub user's profile: login, name, "
                "public profile URL, followers and account details."
            ),
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "GITHUB_LIST_REPOSITORIES_FOR_THE_AUTHENTICATED_USER",
            "description": (
                "List repositories accessible to the authenticated GitHub user. "
                "Use this to answer questions about the user's repos."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "page": {"type": "integer", "description": "Page number (default 1)."},
                    "per_page": {"type": "integer", "description": "Items per page (max 100)."},
                    "sort": {
                        "type": "string",
                        "enum": ["created", "updated", "pushed", "full_name"],
                        "description": "Sort field.",
                    },
                    "type": {
                        "type": "string",
                        "enum": ["all", "owner", "public", "private", "member"],
                        "description": "Repository filter.",
                    },
                    "direction": {
                        "type": "string",
                        "enum": ["asc", "desc", ""],
                        "description": "Sort direction.",
                    },
                },
                "required": [],
            },
        },
    },
]


def _dump(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump()
    if value is None or isinstance(value, (dict, list, str, int, float, bool)):
        return value
    return str(value)


def execute_tool(name: str, arguments: dict[str, Any]) -> str:
    """Run one Composio catalog tool and return a compact JSON string."""
    try:
        result = _dump(get_session().execute(name, arguments=arguments or {}))
        if not isinstance(result, dict):
            result = {"data": result}
        data = result.get("data", result)
        # Keep tool results compact so the follow-up model call stays small.
        if isinstance(data, dict) and isinstance(data.get("repositories"), list):
            repos = [
                r.get("full_name") for r in data["repositories"][:50]
                if isinstance(r, dict) and r.get("full_name")
            ]
            data = {"repositories": repos, "count": len(repos)}
        payload = {"log_id": result.get("log_id"), "data": data}
        text = json.dumps(payload, ensure_ascii=False, default=str)
        return text[:4000]
    except Exception as exc:
        return json.dumps({"error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False)
