"""Semantic finding (Part 49).

Ranks text chunks by token overlap with a query. An empty query returns nothing,
and a zero-overlap chunk is not returned.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping

from adverge.knowledge.reranker import tokenize


def find(query: str, chunks: Iterable[Mapping[str, Any]], *, limit: int = 5) -> Dict[str, Any]:
    terms = set(tokenize(query))
    if not terms:
        return {"hits": [], "count": 0}
    scored = []
    for chunk in chunks:
        overlap = len(terms & set(tokenize(str(chunk.get("text", "")))))
        if overlap:
            scored.append({"chunk": dict(chunk), "score": overlap})
    scored.sort(key=lambda row: (-row["score"], str(row["chunk"].get("id"))))
    return {"hits": scored[:max(1, limit)], "count": min(len(scored), max(1, limit))}
