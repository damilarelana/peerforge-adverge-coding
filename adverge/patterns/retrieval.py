"""Pattern retrieval (Part 49).

Ranks patterns by tag overlap with a query. An empty query returns nothing, and
a pattern with no matching tag is not returned.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List

from adverge.knowledge.reranker import tokenize


def search(query: str, patterns: Iterable[Dict[str, Any]], *,
           limit: int = 5) -> Dict[str, Any]:
    terms = set(tokenize(query))
    if not terms:
        return {"hits": [], "count": 0}
    scored = []
    for pattern in patterns:
        tags = {str(tag).lower() for tag in pattern.get("tags", [])}
        matched = sorted(terms & tags)
        if matched:
            scored.append({"pattern": pattern, "matched": matched})
    scored.sort(key=lambda row: (-len(row["matched"]), str(row["pattern"].get("id"))))
    return {"hits": scored[:max(1, limit)], "count": min(len(scored), max(1, limit))}
