"""TIRX pattern bridge (Part 251).

Extracts repeated call patterns from a trace as stable signatures with counts.
A pattern seen once is listed but marked provisional.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping

from adverge.tirx.util import args_key


def patterns(calls: Iterable[Mapping[str, Any]], *, minimum: int = 1) -> Dict[str, Any]:
    if minimum < 1:
        raise ValueError("minimum must be >= 1")
    counts: Dict[str, int] = {}
    for call in calls:
        key = args_key(call)
        counts[key] = counts.get(key, 0) + 1
    rows = [{"signature": key, "count": count,
             "state": "supported" if count >= max(2, minimum) else "provisional"}
            for key, count in sorted(counts.items())]
    return {"patterns": rows, "distinct": len(rows),
            "repeated": sum(1 for row in rows if row["state"] == "supported")}
