"""Discovery pattern detection (Part 60).

Groups sources by shared vocabulary and reports clusters with support counts. A
term seen in only one source is not a pattern.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping

from adverge.knowledge.reranker import tokenize


def detect(documents: Iterable[Mapping[str, Any]], *, minimum: int = 2) -> Dict[str, Any]:
    if minimum < 2:
        raise ValueError("minimum must be >= 2")
    seen: Dict[str, List[str]] = {}
    for document in documents:
        ident = str(document.get("id", ""))
        for term in set(tokenize(str(document.get("text", "")))):
            seen.setdefault(term, []).append(ident)
    clusters = [{"term": term, "sources": sorted(ids)}
                for term, ids in sorted(seen.items()) if len(ids) >= minimum]
    return {"clusters": clusters, "count": len(clusters),
            "terms": len(seen)}
