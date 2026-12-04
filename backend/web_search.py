"""Free web search for CodePilot tools.

Uses Bing HTML results when available, with the Wikipedia API as a fallback.
No API key is required.
"""

from __future__ import annotations

import base64
import html as html_lib
import json
import re
from typing import Any

import httpx

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def _clean(value: str) -> str:
    return html_lib.unescape(re.sub(r"<[^>]+>", "", value)).strip()


def _real_url(href: str) -> str:
    href = html_lib.unescape(href)
    match = re.search(r"[?&]u=a1([^&]+)", href)
    if match:
        try:
            raw = match.group(1) + "=" * (-len(match.group(1)) % 4)
            return base64.urlsafe_b64decode(raw).decode(errors="replace")
        except Exception:
            return href
    return href


def _bing(query: str, limit: int) -> list[dict[str, str]]:
    response = httpx.get(
        "https://www.bing.com/search",
        params={"q": query},
        headers=HEADERS,
        timeout=25,
    )
    response.raise_for_status()
    if any(word in response.text.lower() for word in ("captcha", "unusual traffic")):
        raise RuntimeError("Bing challenge page")

    results: list[dict[str, str]] = []
    blocks = re.findall(r'<li class="b_algo".*?</li>', response.text, re.S)
    for block in blocks:
        link = re.search(r'<h2[^>]*>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', block, re.S)
        if not link:
            continue
        snippet = re.search(r"<p[^>]*>(.*?)</p>", block, re.S)
        results.append({
            "title": _clean(link.group(2)),
            "url": _real_url(link.group(1)),
            "snippet": _clean(snippet.group(1))[:300] if snippet else "",
        })
        if len(results) >= limit:
            break
    return results


def _wikipedia(query: str, limit: int) -> list[dict[str, str]]:
    response = httpx.get(
        "https://en.wikipedia.org/w/api.php",
        params={
            "action": "query",
            "list": "search",
            "srsearch": query,
            "format": "json",
            "srlimit": limit,
        },
        headers=HEADERS,
        timeout=25,
    )
    response.raise_for_status()
    data = response.json()
    return [
        {
            "title": item.get("title", ""),
            "url": "https://en.wikipedia.org/wiki/" + item.get("title", "").replace(" ", "_"),
            "snippet": _clean(item.get("snippet", ""))[:300],
        }
        for item in data.get("query", {}).get("search", [])
    ]


def search(query: str, limit: int = 5) -> list[dict[str, str]]:
    """Return a compact list of web results for the given query."""
    query = query.strip()
    if not query:
        return []
    try:
        results = _bing(query, limit)
        if results:
            return results
    except Exception:
        pass
    return _wikipedia(query, limit)


def as_json(query: str, limit: int = 5) -> str:
    results = search(query, limit)
    compact = [
        {
            "title": item.get("title", "")[:100],
            "url": item.get("url", "")[:150],
            "snippet": item.get("snippet", "")[:180],
        }
        for item in results
    ]
    return json.dumps({"query": query, "results": compact}, ensure_ascii=False)[:2500]
