"""Load Agent Skills bundled with CodePilot.

The format follows the open Agent Skills specification: each skill is a folder
containing a ``SKILL.md`` with YAML-style frontmatter (``name`` and
``description`` are required) and Markdown instructions in the body.

Skills are exposed to the model progressively: a compact catalog is injected
into the system prompt, and the full body is loaded on activation (either by a
``LOAD_SKILL`` tool call or by lightweight keyword matching for free models
that do not reliably use function calling).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

SKILLS_DIR = Path(__file__).resolve().parent / "skills"
MAX_BODY_CHARS = 12_000

# Adobe skills are adapted for CodePilot: the original workflow assumes Adobe's
# MCP connector, which this app does not bundle. Gate them on Adobe brand words
# so generic words like "image" or "review" do not trigger them by accident.
ADOBE_HINTS = {
    "adobe", "photoshop", "lightroom", "acrobat", "firefly", "illustrator",
    "indesign", "premiere", "express", "creativecloud", "creative",
}

ADOBE_COMPATIBILITY = """## CodePilot compatibility — read this first

The original Adobe workflow below assumes Adobe MCP tools (`adobe_mandatory_init`, `pdf_*`, `image_*`, `asset_*`, `boards_*`, `font_*`, `video_*`, `ToolSearch`, `AskUserQuestion`, widgets). CodePilot does **not** have those tools, so do not call them and do not claim to have used them.

Use this fallback instead:
1. Ask the user to attach the files or give public HTTPS links. Never invent file names, asset IDs or results.
2. Do what CodePilot can actually do: `WEB_SEARCH` / `FIRECRAWL_CRAWL_V2` for research and docs, image understanding for attached images, `GENERATE_IMAGE` for new images, and `EXEC_IN_SANDBOX` only if it is configured.
3. For Adobe-only operations, give clear step-by-step instructions for the relevant Adobe app (Photoshop, Acrobat, Express, Firefly, Lightroom, etc.) that the user can perform, or a Python script they can run locally. Say plainly which step could not be performed here.
4. When a bundled script exists, list its path from "Bundled resources" and note that it needs Python with the stated dependencies (for example Pillow / numpy) and a working sandbox.
5. If the user says an Adobe connector is configured in CodePilot, prefer the original tool steps below; otherwise always follow this fallback.

The original Adobe instructions follow unchanged for reference.

---

"""

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "for",
    "from", "get", "how", "in", "into", "is", "it", "its", "of", "on", "or",
    "that", "the", "this", "to", "use", "using", "when", "with", "you",
    "your", "write", "work", "asks", "asked", "help", "should", "need",
}


def _parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Read a small, forgiving subset of YAML frontmatter without dependencies."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text.strip()
    end = next(
        (i for i in range(1, len(lines)) if lines[i].strip() == "---"), None
    )
    if end is None:
        return {}, text.strip()
    props: dict[str, str] = {}
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[:1].isspace() or ":" not in line:
            continue  # nested metadata is not needed for activation
        key, value = line.split(":", 1)
        props[key.strip()] = value.strip().strip('"\'')
    body = "\n".join(lines[end + 1 :]).strip()
    return props, body


def _is_adobe(name: str) -> bool:
    return name in {"adobe", "configure"} or name.startswith("adobe-")


def load_skills() -> dict[str, dict[str, Any]]:
    """Discover and parse all bundled skills, keyed by name."""
    skills: dict[str, dict[str, Any]] = {}
    if not SKILLS_DIR.exists():
        return skills
    for path in sorted(SKILLS_DIR.glob("*/SKILL.md")):
        try:
            props, body = _parse_frontmatter(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            continue
        name = props.get("name", "").strip()
        description = props.get("description", "").strip()
        if not name or not description or name != path.parent.name:
            continue
        resources = [
            str(p.relative_to(path.parent))
            for p in sorted(path.parent.rglob("*"))
            if p.is_file() and p.name != "SKILL.md"
        ][:20]
        if _is_adobe(name):
            body = ADOBE_COMPATIBILITY + body
        truncated = len(body) > MAX_BODY_CHARS
        skills[name] = {
            "name": name,
            "description": description,
            "body": body[:MAX_BODY_CHARS]
            + ("\n\n[Truncated — full instructions: " + str(path) + "]" if truncated else ""),
            "path": str(path),
            "resources": resources,
            "adobe": _is_adobe(name),
        }
    return skills


SKILLS = load_skills()


def catalog() -> str:
    """Tier-1 prompt block: names and descriptions only."""
    if not SKILLS:
        return ""
    lines = ["<available_skills>"]
    for skill in SKILLS.values():
        lines.append("<skill>")
        lines.append("<name>" + skill["name"] + "</name>")
        # No <location>: CodePilot activates by name via LOAD_SKILL, not file reads.
        desc = skill["description"]
        if skill.get("adobe"):
            desc += " [Adobe: fallback guidance]"
        # A short catalog keeps the system prompt within free-provider limits;
        # full descriptions stay available to keyword matching and LOAD_SKILL.
        if len(desc) > 80:
            desc = desc[:77].rsplit(" ", 1)[0] + "..."
        lines.append("<description>" + desc + "</description>")
        lines.append("</skill>")
    lines.append("</available_skills>")
    return "\n".join(lines)


def instructions() -> str:
    """System-prompt section that teaches the model how to use skills."""
    block = catalog()
    if not block:
        return ""
    return (
        "\n\nSkills: specialized instructions you can load on demand.\n"
        + block
        + "\nWhen a task matches a skill's description, call the LOAD_SKILL "
        "tool with its name before answering, then follow the loaded "
        "instructions. If the task matches several skills, pick the most "
        "specific one. A 'Preloaded skill hint' is only a short summary; call "
        "LOAD_SKILL for the complete instructions before relying on them. Do "
        "not claim to have used a skill you did not load."
    )


def summary(name: str, limit: int = 1200) -> str:
    """Short activation hint; call LOAD_SKILL for the full instructions."""
    skill = SKILLS.get((name or "").strip())
    if not skill:
        return ""
    body = skill["body"]
    text = body if len(body) <= limit else body[:limit].rsplit("\n", 1)[0] + "\n..."
    return (
        "# Skill hint: " + skill["name"] + "\n" + text
        + "\n\nCall LOAD_SKILL with name='" + skill["name"]
        + "' if you need the complete instructions."
    )


def get_skill(name: str) -> str:
    """Tier-2 activation: return the full instructions for one skill."""
    skill = SKILLS.get((name or "").strip())
    if not skill:
        available = ", ".join(SKILLS) or "(none)"
        return "Unknown skill: " + str(name) + ". Available skills: " + available
    text = "# Skill: " + skill["name"] + "\n\n" + skill["body"]
    if skill["resources"]:
        text += "\n\nBundled resources:\n- " + "\n- ".join(skill["resources"])
    return text


def _tokens(text: str) -> set[str]:
    return {
        t for t in re.findall(r"[\w\-]{2,}", (text or "").lower())
        if t not in STOPWORDS and not t.isdigit()
    }


def match(message: str) -> str | None:
    """Keyword-based activation fallback for models without reliable tools."""
    if not SKILLS or not message:
        return None
    text = (message or "").lower()
    for name in SKILLS:
        if re.search(r"(^|\s)/" + re.escape(name) + r"(\s|$)", text):
            return name  # explicit /skill-name command
    words = _tokens(message)
    best_name: str | None = None
    best_score = 0
    for name, skill in SKILLS.items():
        if skill.get("adobe") and not (words & ADOBE_HINTS):
            continue
        keywords = _tokens(name.replace("-", " ")) | _tokens(skill["description"])
        score = len(words & keywords)
        if score > best_score:
            best_name, best_score = name, score
    return best_name if best_score >= 2 else None


def list_skills() -> list[dict[str, str]]:
    """Compact skill metadata for an API endpoint or UI."""
    return [
        {
            "name": s["name"],
            "description": s["description"],
            "adobe": bool(s.get("adobe")),
        }
        for s in SKILLS.values()
    ]
