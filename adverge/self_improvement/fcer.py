"""Failure-cause evidence ranking (Part 39).

Ranks candidate causes by counted evidence and reports the leader's share. With
no evidence there is no ranking, rather than a default guess.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def rank(evidence: Iterable[str]) -> Dict[str, Any]:
    counts: Dict[str, int] = {}
    for cause in evidence:
        counts[str(cause)] = counts.get(str(cause), 0) + 1
    if not counts:
        return {"causes": [], "top": None, "observed": False}
    rows = sorted(counts.items(), key=lambda row: (-row[1], row[0]))
    total = sum(counts.values())
    return {"causes": [{"cause": cause, "count": count,
                        "share": round(count / total, 4)} for cause, count in rows],
            "top": rows[0][0], "observed": True}
