"""Blind-spot check (Part 202).

Checks whether a claim touches a known gap. A match is reported with the gap id;
no match returns an empty list, never a fabricated pass.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping

from adverge.knowledge.reranker import tokenize


def check(claim: str, gaps: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    terms = set(tokenize(claim))
    if not terms:
        return {"touches": [], "clear": False, "reason": "empty claim"}
    hits: List[str] = []
    for gap in gaps:
        text = " ".join(str(gap.get(key, "")) for key in ("id", "kind", "evidence"))
        if terms & set(tokenize(text)):
            hits.append(str(gap.get("id")))
    return {"touches": hits, "clear": not hits, "reason": "" if hits else "no gap touched"}
