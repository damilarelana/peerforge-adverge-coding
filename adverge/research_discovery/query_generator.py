"""Research query generation (Part 60).

Builds probe queries from a goal and known gaps. A query that repeats one already
issued is dropped, and the generator never emits an empty string.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


def generate(goal: str, gaps: Iterable[str], *, limit: int = 5) -> Dict[str, Any]:
    goal_text = (goal or "").strip()
    if not goal_text:
        raise ValueError("goal is required")
    if limit < 1:
        raise ValueError("limit must be >= 1")
    queries: List[str] = []
    for gap in gaps:
        text = str(gap).strip()
        if text and text not in queries:
            queries.append(text)
    if not queries:
        queries.append("evidence for: %s" % goal_text)
    queries = queries[:limit]
    return {"goal": goal_text, "queries": queries, "count": len(queries)}
