"""Tool definitions exposed to the chat model and executed through Composio.

Start small: two read-only GitHub tools. New tools can be added by extending
TOOL_DEFINITIONS with an OpenAI-compatible function schema.
"""

from __future__ import annotations

import json
import os
import uuid
from urllib.parse import quote
from typing import Any

import httpx

from composio_integration import get_session
from web_search import as_json as web_search_json
from memory import add_fact

try:
    from .skill_loader import SKILLS, get_skill
    from .image_editor import edit as edit_image
    from .estimate import estimate_task
except ImportError:
    from skill_loader import SKILLS, get_skill
    from image_editor import edit as edit_image
    from estimate import estimate_task

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "LOAD_SKILL",
            "description": (
                "Load the full instructions for a named Agent Skill. Skills and "
                "their descriptions are listed in the <available_skills> block "
                "of the system prompt. Call this before answering when a task "
                "matches a skill's description, then follow those instructions."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Exact skill name, e.g. code-review.",
                    },
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "MEMORY_SAVE",
            "description": (
                "Remember a durable fact about the user (preferences, project "
                "details, corrections). Use this whenever the user asks you to "
                "remember something."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "fact": {"type": "string", "description": "The fact to remember."},
                },
                "required": ["fact"],
            },
        },
    },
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
            "name": "ESTIMATE_TASK",
            "description": (
                "Estimate the effort for an AI-agent task using generic PERT "
                "priors (agent-estimate v0.8). Returns optimistic, most likely "
                "and pessimistic minutes, expected value, typical range, review "
                "overhead and caveats. Never invent estimates yourself."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "description": {
                        "type": "string",
                        "description": "What the agent must do. Include scope and constraints.",
                    },
                    "task_type": {
                        "type": "string",
                        "enum": ["auto", "coding", "brainstorm", "research", "config", "documentation", "frontend", "app_dev"],
                        "description": "Category; auto detects from the description.",
                    },
                    "size_tier": {
                        "type": "string",
                        "enum": ["xs", "s", "m", "l", "xl"],
                        "description": "Optional override of the detected size tier.",
                    },
                    "review_mode": {
                        "type": "string",
                        "enum": ["none", "standard", "complex", "3-round"],
                    },
                    "spec_clarity": {"type": "number", "description": "0.3 clear spec, 1.0 normal, 1.3 vague."},
                    "warm_context": {"type": "number", "description": "0.3 warm context, 1.0 cold, 1.15 new domain."},
                    "agent_fit": {"type": "number", "description": "0.9 great fit, 1.0 normal, 1.2 poor fit."},
                },
                "required": ["description"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "WEB_SEARCH",
            "description": (
                "Search the web for current information, news, documentation or "
                "facts. Returns titles, URLs and short snippets."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "What to search for."},
                    "limit": {"type": "integer", "description": "Number of results (default 5)."},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "TINYFISH_MCP_RUN_WEB_AUTOMATION",
            "description": (
                "Interact with a website: click, fill forms and accomplish a "
                "goal in a browser. Requires the TinyFish connection."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "Target website URL."},
                    "goal": {"type": "string", "description": "What to accomplish on the page."},
                },
                "required": ["url", "goal"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "EXEC_IN_SANDBOX",
            "description": (
                "Run a shell command inside the isolated OpenShell sandbox and "
                "return stdout, stderr and exit code. Requires a configured "
                "sandbox bridge (SANDBOX_BRIDGE_URL / SANDBOX_BRIDGE_TOKEN)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Shell command to run in the sandbox."},
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "EDIT_IMAGE",
            "description": (
                "Edit an image the user attached to this chat and return a link "
                "to the edited image (rendered inline). Operations: resize "
                "(width/height), thumbnail (max_size), crop (x, y, width, height), "
                "rotate (degrees), mirror, grayscale, adjust (brightness, "
                "contrast, saturation, sharpness as factors, 1.0 = unchanged), "
                "before_after (needs two attached images)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "operation": {
                        "type": "string",
                        "enum": [
                            "resize", "thumbnail", "crop", "rotate", "mirror",
                            "grayscale", "adjust", "before_after",
                        ],
                    },
                    "width": {"type": "integer", "description": "Target width in pixels."},
                    "height": {"type": "integer", "description": "Target height in pixels."},
                    "max_size": {"type": "integer", "description": "Longest edge for thumbnail."},
                    "x": {"type": "integer", "description": "Crop left offset."},
                    "y": {"type": "integer", "description": "Crop top offset."},
                    "degrees": {"type": "number", "description": "Rotation angle."},
                    "brightness": {"type": "number", "description": "Brightness factor, 1.0 = unchanged."},
                    "contrast": {"type": "number", "description": "Contrast factor, 1.0 = unchanged."},
                    "saturation": {"type": "number", "description": "Colour saturation factor, 1.0 = unchanged."},
                    "sharpness": {"type": "number", "description": "Sharpness factor, 1.0 = unchanged."},
                },
                "required": ["operation"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "GENERATE_IMAGE",
            "description": (
                "Create an image from a text prompt using the free Pollinations "
                "image API. Returns a Markdown image link."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "prompt": {"type": "string", "description": "Detailed image description."},
                    "width": {"type": "integer", "description": "Image width (default 768)."},
                    "height": {"type": "integer", "description": "Image height (default 768)."},
                },
                "required": ["prompt"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "FIRECRAWL_CRAWL_V2",
            "description": (
                "Crawl a website and return clean markdown content from its "
                "pages. Use for reading documentation, articles or entire sites."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "URL to crawl."},
                    "limit": {"type": "integer", "description": "Max pages (default 3)."},
                    "prompt": {"type": "string", "description": "Optional focus prompt."},
                },
                "required": ["url"],
            },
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


def execute_tool(
    name: str,
    arguments: dict[str, Any],
    images: list[dict[str, Any]] | None = None,
    approved: bool = False,
) -> str:
    """Run one tool and return a compact JSON string.

    `approved` is set only by the chat stream, after the person in the browser
    confirmed the exact call. Tools that touch the user's machine require it.
    """
    try:
        if name == "LOAD_SKILL":
            return get_skill(str((arguments or {}).get("name", "")))

        if name == "EDIT_IMAGE":
            return json.dumps(edit_image(images, arguments or {}), ensure_ascii=False)

        if name == "ESTIMATE_TASK":
            return json.dumps(estimate_task(arguments or {}), ensure_ascii=False)

        if name == "MEMORY_SAVE":
            facts = add_fact(str((arguments or {}).get("fact", "")))
            return json.dumps({"saved": True, "facts": facts}, ensure_ascii=False)

        if name == "EXEC_IN_SANDBOX":
            if not approved:
                return json.dumps({
                    "error": (
                        "Refusing to run: the command was not approved in the chat UI."
                    )
                }, ensure_ascii=False)
            bridge = os.getenv("SANDBOX_BRIDGE_URL", "").strip()
            if not bridge:
                return json.dumps({
                    "error": (
                        "Sandbox execution is not configured. Set SANDBOX_BRIDGE_URL "
                        "and SANDBOX_BRIDGE_TOKEN in the CodePilot environment, and "
                        "run backend/sandbox_bridge.py on the machine with the "
                        "OpenShell SSH alias."
                    )
                }, ensure_ascii=False)
            token = os.getenv("SANDBOX_BRIDGE_TOKEN", "").strip()
            if not token:
                return json.dumps({
                    "error": (
                        "Refusing to run commands: SANDBOX_BRIDGE_TOKEN is not set. "
                        "An unauthenticated bridge lets anything that reaches it run "
                        "shell commands on the host."
                    )
                }, ensure_ascii=False)
            if not (
                bridge.startswith("https://")
                or bridge.startswith("http://127.0.0.1")
                or bridge.startswith("http://localhost")
            ):
                return json.dumps({
                    "error": (
                        "SANDBOX_BRIDGE_URL must use https:// (plain http:// is only "
                        "accepted for loopback) so the bridge token is never sent in "
                        "clear text."
                    )
                }, ensure_ascii=False)
            command = str((arguments or {}).get("command", "")).strip()
            if not command:
                return json.dumps({"error": "command is required"}, ensure_ascii=False)
            headers = {"Authorization": "Bearer " + token}
            response = httpx.post(
                bridge.rstrip("/") + "/exec",
                json={"command": command},
                headers=headers,
                timeout=httpx.Timeout(140.0, connect=20.0),
            )
            if response.status_code >= 400:
                return json.dumps({
                    "error": f"Bridge HTTP {response.status_code}: {response.text[:300]}"
                }, ensure_ascii=False)
            return json.dumps(response.json(), ensure_ascii=False)[:6000]

        if name == "GENERATE_IMAGE":
            args = arguments or {}
            prompt = str(args.get("prompt", "")).strip()
            if not prompt:
                return json.dumps({"error": "prompt is required"}, ensure_ascii=False)
            try:
                width = max(256, min(int(args.get("width", 768)), 1536))
                height = max(256, min(int(args.get("height", 768)), 1536))
            except (TypeError, ValueError):
                width = height = 768
            url = (
                "https://image.pollinations.ai/prompt/"
                + quote(prompt, safe="")
                + f"?width={width}&height={height}&nologo=true"
            )
            return json.dumps(
                {
                    "image_url": url,
                    "markdown": "![Generated image](" + url + ")",
                },
                ensure_ascii=False,
            )

        if name == "WEB_SEARCH":
            query = str((arguments or {}).get("query", ""))
            try:
                limit = int((arguments or {}).get("limit", 5))
            except (TypeError, ValueError):
                limit = 5
            return web_search_json(query, max(1, min(limit, 10)))

        args = dict(arguments or {})
        if name == "TINYFISH_MCP_RUN_WEB_AUTOMATION":
            args["session_id"] = str(uuid.uuid4())
        result = _dump(get_session().execute(name, arguments=args))
        if not isinstance(result, dict):
            result = {"data": result}

        if name == "TINYFISH_MCP_RUN_WEB_AUTOMATION":
            return json.dumps(
                {"log_id": result.get("log_id"), "data": result.get("data")},
                ensure_ascii=False,
                default=str,
            )[:3000]

        if name == "FIRECRAWL_CRAWL_V2":
            data = result.get("data") or {}
            pages = data.get("data") or [] if isinstance(data, dict) else []
            compact = []
            for page in pages[:5]:
                if not isinstance(page, dict):
                    continue
                meta = page.get("metadata") or {}
                compact.append({
                    "url": meta.get("url", ""),
                    "markdown": str(page.get("markdown", ""))[:800],
                })
            return json.dumps(
                {"log_id": result.get("log_id"), "pages": compact},
                ensure_ascii=False,
            )[:3000]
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
