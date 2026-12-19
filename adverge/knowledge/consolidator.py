"""Knowledge consolidation (Part 43).

Near-duplicate entries are merged instead of accumulated. The survivor is the
newest entry at or above the similarity threshold; the loser's tags are carried
over and its id recorded, so the merge is reversible by inspection.
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping

from adverge.knowledge.reranker import tokenize

DEFAULT_THRESHOLD = 0.8


def _similarity(left: Mapping[str, Any], right: Mapping[str, Any]) -> float:
    a = set(tokenize(str(left.get("text", "")) + " " + str(left.get("title", ""))))
    b = set(tokenize(str(right.get("text", "")) + " " + str(right.get("title", ""))))
    if not a or not b:
        return 0.0
    return round(len(a & b) / len(a | b), 4)


def consolidate(entries: List[Dict[str, Any]], *,
                threshold: float = DEFAULT_THRESHOLD) -> Dict[str, Any]:
    if not 0.0 < threshold <= 1.0:
        raise ValueError("threshold must be in (0, 1]")
    ordered = sorted(entries, key=lambda row: str(row.get("updated_at", "")),
                     reverse=True)
    kept: List[Dict[str, Any]] = []
    merged: List[Dict[str, Any]] = []
    for entry in ordered:
        match = next((row for row in kept
                      if _similarity(row, entry) >= threshold), None)
        if match is None:
            kept.append(dict(entry))
            continue
        merged.append({"into": match.get("id"), "from": entry.get("id"),
                       "similarity": _similarity(match, entry)})
        match["tags"] = sorted(set(match.get("tags", [])) | set(entry.get("tags", [])))
        match.setdefault("merged_ids", []).append(entry.get("id"))
    return {"before": len(entries), "after": len(kept),
            "merged": merged, "entries": kept}
