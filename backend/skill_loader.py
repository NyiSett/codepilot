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
        skills[name] = {
            "name": name,
            "description": description,
            "body": body[:MAX_BODY_CHARS],
            "path": str(path),
            "resources": resources,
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
        lines.append("<description>" + skill["description"] + "</description>")
        lines.append("<location>" + skill["path"] + "</location>")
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
        "specific one. If a skill body is already included in this prompt as "
        "'Preloaded skill', do not call LOAD_SKILL for it again. Do not claim "
        "to have used a skill you did not load."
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
        keywords = _tokens(name.replace("-", " ")) | _tokens(skill["description"])
        score = len(words & keywords)
        if score > best_score:
            best_name, best_score = name, score
    return best_name if best_score >= 2 else None


def list_skills() -> list[dict[str, str]]:
    """Compact skill metadata for an API endpoint or UI."""
    return [
        {"name": s["name"], "description": s["description"]}
        for s in SKILLS.values()
    ]
