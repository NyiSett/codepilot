"""Task-effort estimation for CodePilot.

A small, dependency-free port of the useful parts of ``agent-estimate`` v0.8:
size-tier baselines, PERT arithmetic, category priors, modifiers and additive
review overhead. Values are generic priors — not calibrated to any team — and
the report says so explicitly.
"""

from __future__ import annotations

import math
import re
from typing import Any

TIER_BASELINES: dict[str, tuple[float, float, float]] = {
    "xs": (5.0, 10.0, 20.0),
    "s": (12.0, 23.0, 40.0),
    "m": (25.0, 50.0, 90.0),
    "l": (45.0, 95.0, 180.0),
    "xl": (90.0, 180.0, 360.0),
}

CATEGORY_BASELINES: dict[str, tuple[float, float, float]] = {
    "brainstorm": (5.0, 10.0, 15.0),
    "research-shallow": (10.0, 20.0, 30.0),
    "research-deep": (25.0, 35.0, 50.0),
    "config": (10.0, 20.0, 35.0),
    "documentation": (10.0, 25.0, 45.0),
    "frontend-content": (15.0, 25.0, 40.0),
    "frontend-build": (40.0, 60.0, 90.0),
    "app_dev": (45.0, 95.0, 180.0),
}

TIER_SCALE = {"xs": 0.5, "s": 1.0, "m": 1.5, "l": 2.0, "xl": 3.0}
TIER_ORDER = ["xs", "s", "m", "l", "xl"]
REVIEW_MINUTES = {"none": 0.0, "standard": 15.0, "complex": 25.0, "3-round": 35.0}

SIZE_SIGNALS = [
    (r"\b(trivial|typo|one[- ]?liner|rename)\b", "xs"),
    (r"\b(small|simple|quick|minor|stub)\b", "s"),
    (r"\b(medium|moderate|standard|typical)\b", "m"),
    (r"\b(large|complex|multi[- ]?file|significant)\b", "l"),
    (r"\b(epic|massive|rewrite|overhaul|redesign)\b", "xl"),
]
COMPLEXITY_SIGNALS = [
    r"\b(database|migration|schema)\b",
    r"\b(security|auth|encrypt|token)\b",
    r"\b(api|endpoint|rest|graphql)\b",
    r"\b(test|coverage|ci|pipeline)\b",
    r"\b(refactor|restructure|architecture)\b",
]
DEEP_RESEARCH = re.compile(
    r"\b(deep|thorough|comprehensive|in[-\s]?depth|extensive|detailed|"
    r"literature review|systematic|full|complete)\b",
    re.I,
)
LIST_ITEM = re.compile(r"(?m)^\s*(?:[-*+]\s+|\d+[.)]\s+)")
FILE_REF = re.compile(r"`([^`\n]+)`")


def _bump(tier: str, steps: int) -> str:
    idx = min(TIER_ORDER.index(tier) + steps, len(TIER_ORDER) - 1)
    return TIER_ORDER[idx]


def _detect_tier(text: str) -> tuple[str, list[str]]:
    tier = "m"
    signals: list[str] = []
    for pattern, detected in SIZE_SIGNALS:
        if re.search(pattern, text, re.I):
            tier = detected
            signals.append("size keyword: " + detected)
            break
    items = len(LIST_ITEM.findall(text))
    if items > 6:
        tier = _bump(tier, 2)
        signals.append(str(items) + " scope items")
    elif items > 3:
        tier = _bump(tier, 1)
        signals.append(str(items) + " scope items")
    concerns = sum(1 for pattern in COMPLEXITY_SIGNALS if re.search(pattern, text, re.I))
    if concerns >= 3:
        tier = _bump(tier, 1)
        signals.append(str(concerns) + " complexity concerns")
    files = {
        value.strip()
        for value in FILE_REF.findall(text)
        if value.strip() and ("/" in value or "." in value)
    }
    if len(files) > 3:
        tier = _bump(tier, 1)
        signals.append(str(len(files)) + " file references")
    return tier, signals


def _detect_type(text: str) -> str:
    lowered = text.lower()
    if re.search(r"\b(brainstorm|ideate|explore ideas?|spike|discovery)\b", lowered):
        if re.search(r"\b(research|source|source|citation|benchmark|landscape)\b", lowered):
            return "research"
        return "brainstorm"
    if re.search(
        r"\b(research|investigate|analy[sz]e|survey|audit|compare|benchmark)\b", lowered
    ):
        return "research"
    if re.search(r"\b(deploy|provision|infra|ci/cd|pipeline|config(?:ure|uration)?)\b", lowered):
        return "config"
    if re.search(r"\b(docs?|readme|documentation|changelog)\b", lowered):
        return "documentation"
    if re.search(r"\b(ui|page|landing|screen|frontend|component|css)\b", lowered):
        return "frontend"
    if re.search(r"\b(app shell|desktop app|mobile app|electron)\b", lowered):
        return "app_dev"
    return "coding"


def _number(value: Any, default: float, low: float, high: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


def estimate_task(args: dict[str, Any]) -> dict[str, Any]:
    """Return a PERT-style effort estimate with provenance and caveats."""
    args = args or {}
    description = str(args.get("description") or args.get("task") or "").strip()
    if not description:
        return {"error": "description is required"}
    if len(description) > 12000:
        description = description[:12000]

    task_type = str(args.get("task_type") or "auto").strip().lower()
    if task_type == "auto" or task_type not in {
        "coding", "brainstorm", "research", "config", "documentation", "frontend", "app_dev"
    }:
        task_type = _detect_type(description)

    tier, signals = _detect_tier(description)
    requested_tier = str(args.get("size_tier") or "").strip().lower()
    if requested_tier in TIER_BASELINES:
        tier = requested_tier
        signals.append("size tier supplied by caller")

    if task_type == "coding":
        o, m, p = TIER_BASELINES[tier]
        model = "coding-tier-pert"
    else:
        key = task_type
        if task_type == "research":
            key = "research-deep" if DEEP_RESEARCH.search(description) else "research-shallow"
        if task_type == "frontend":
            key = "frontend-content" if re.search(r"\b(text|copy|content|label)\b", description, re.I) else "frontend-build"
        o, m, p = CATEGORY_BASELINES[key]
        scale = TIER_SCALE[tier]
        o, m, p = (o * scale, m * scale, p * scale)
        model = key + "-flat"

    spec = _number(args.get("spec_clarity"), 1.0, 0.3, 1.3)
    warm = _number(args.get("warm_context"), 1.0, 0.3, 1.15)
    fit = _number(args.get("agent_fit"), 1.0, 0.9, 1.2)
    product = spec * warm * fit
    clamped = product < 0.10
    factor = 0.10 if clamped else product
    o, m, p = (o * factor, m * factor, p * factor)

    review = str(args.get("review_mode") or "none").strip().lower()
    if review not in REVIEW_MINUTES:
        review = "none"
    overhead = REVIEW_MINUTES[review]
    o, m, p = (o + overhead, m + overhead, p + overhead)

    expected = (o + 4 * m + p) / 6
    sigma = (p - o) / 6
    low = max(0.0, expected - sigma)
    high = expected + sigma

    def rnd(value: float) -> float:
        return round(value, 1)

    markdown = (
        "| Field | Value |\n|---|---|\n"
        "| Task type | " + task_type + " |\n"
        "| Size tier | " + tier + " |\n"
        "| Model | " + model + " |\n"
        "| Optimistic | " + str(rnd(o)) + " min |\n"
        "| Most likely | " + str(rnd(m)) + " min |\n"
        "| Pessimistic | " + str(rnd(p)) + " min |\n"
        "| PERT expected | " + str(rnd(expected)) + " min |\n"
        "| Typical range (±1σ) | " + str(rnd(low)) + "–" + str(rnd(high)) + " min |\n"
        "| Review overhead | " + str(rnd(overhead)) + " min (" + review + ") |\n"
        "| Modifier product | " + str(round(factor, 2)) + (" (clamped)" if clamped else "") + " |\n"
        "| Token forecast | unavailable — no calibrated prior |\n\n"
        "These are generic priors from agent-estimate v0.8, not calibrated to "
        "your team. Validate against actual work before planning deadlines."
    )
    return {
        "task_type": task_type,
        "size_tier": tier,
        "model": model,
        "signals": signals,
        "optimistic_minutes": rnd(o),
        "most_likely_minutes": rnd(m),
        "pessimistic_minutes": rnd(p),
        "expected_minutes": rnd(expected),
        "sigma_minutes": rnd(sigma),
        "range_minutes": [rnd(low), rnd(high)],
        "review_minutes": rnd(overhead),
        "modifier_product": round(factor, 2),
        "markdown": markdown,
    }
