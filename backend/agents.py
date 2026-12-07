"""Specialist personas for the CodePilot "Crew".

Each agent has its own system prompt and tool allowlist. `auto` is the
orchestrator: it picks a specialist from the user's message before the main
model call, and the chosen agent is reported as a working step.
"""

from __future__ import annotations

from typing import Any

BASE_PROMPT = (
    "You are a precise, expert assistant. Be concise but thorough, state "
    "assumptions briefly, and put complete code inside fenced blocks with a "
    "language label when you write code."
)

AGENTS: dict[str, dict[str, Any]] = {
    "general": {
        "name": "CodePilot",
        "emoji": "🧑‍💻",
        "system": BASE_PROMPT + " You are a general-purpose coding and research assistant.",
        "tools": None,  # all tools
        "keywords": [],
    },
    "lawyer": {
        "name": "AI Lawyer",
        "emoji": "⚖️",
        "system": (
            BASE_PROMPT + " You are a legal research assistant. Summarize laws, "
            "regulations, contracts and case law using web sources you actually "
            "look up. Cite the URLs you found. Always include a short disclaimer "
            "that this is research support, not legal advice, and that the user "
            "should consult a qualified lawyer for decisions."
        ),
        "tools": ["LOAD_SKILL", "EDIT_IMAGE", "ESTIMATE_TASK", "WEB_SEARCH", "FIRECRAWL_CRAWL_V2", "GENERATE_IMAGE", "EXEC_IN_SANDBOX", "MEMORY_SAVE"],
        "keywords": [
            "law", "legal", "lawyer", "court", "case", "contract", "clause",
            "statute", "regulation", "compliance", "liability", "知识产权",
            "ဥပဒေ", "တရား", "စာချုပ်",
        ],
    },
    "social": {
        "name": "AI Social Media",
        "emoji": "📱",
        "system": (
            BASE_PROMPT + " You are a social media marketing assistant. Research "
            "current trends, competitors and platform conventions with the web "
            "tools, then draft platform-specific posts, captions, hashtags and "
            "campaign ideas. Give a short rationale for each choice and never "
            "invent metrics or claims."
        ),
        "tools": [
            "LOAD_SKILL",
            "EDIT_IMAGE",
            "ESTIMATE_TASK",
            "WEB_SEARCH", "FIRECRAWL_CRAWL_V2", "GENERATE_IMAGE", "EXEC_IN_SANDBOX",
            "TINYFISH_MCP_RUN_WEB_AUTOMATION", "MEMORY_SAVE",
        ],
        "keywords": [
            "social", "marketing", "post", "caption", "hashtag", "campaign",
            "instagram", "tiktok", "facebook", "linkedin", "twitter", "x.com",
            "trend", "audience", "brand", "content", "စီးပွားရေး", "စျေးကွက်",
        ],
    },
    "data": {
        "name": "AI Data Research",
        "emoji": "📊",
        "system": (
            BASE_PROMPT + " You are a data research and analytics assistant. "
            "Gather information from the web, structure it into tables or clear "
            "summaries, compute simple statistics carefully, and explain your "
            "method and sources. State uncertainty explicitly and never fabricate "
            "numbers."
        ),
        "tools": ["LOAD_SKILL", "EDIT_IMAGE", "ESTIMATE_TASK", "WEB_SEARCH", "FIRECRAWL_CRAWL_V2", "GENERATE_IMAGE", "EXEC_IN_SANDBOX", "MEMORY_SAVE"],
        "keywords": [
            "data", "analyze", "analysis", "statistics", "chart", "dataset",
            "research", "compare", "benchmark", "numbers", "report", "survey",
            "အချက်အလက်", "ခွဲခြမ်းစိတ်ဖြာ",
        ],
    },
}


def resolve_agent(agent: str, message: str) -> str:
    """Pick the specialist for `auto` mode using lightweight keyword routing."""
    if agent in AGENTS:
        return agent
    text = (message or "").lower()
    scores: dict[str, int] = {}
    for key, cfg in AGENTS.items():
        if key == "general":
            continue
        scores[key] = sum(1 for word in cfg["keywords"] if word.lower() in text)
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "general"


def tools_for(agent: str) -> list[dict[str, Any]] | None:
    """Return the OpenAI function definitions allowed for an agent."""
    from tools import TOOL_DEFINITIONS

    allow = AGENTS.get(agent, AGENTS["general"])["tools"]
    if allow is None:
        return TOOL_DEFINITIONS
    return [t for t in TOOL_DEFINITIONS if t["function"]["name"] in allow]
