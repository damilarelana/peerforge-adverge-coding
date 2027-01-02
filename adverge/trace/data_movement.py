"""Trace data movement (Part 227).

Records bytes moved per stage and reports the total and the largest stage. A
missing stage is absent, not zero.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def summarise(movements: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    totals: Dict[str, int] = {}
    for row in movements:
        stage = str(row.get("stage", "unknown"))
        totals[stage] = totals.get(stage, 0) + max(0, int(row.get("bytes", 0)))
    if not totals:
        return {"stages": 0, "total_bytes": 0, "largest": None}
    largest = max(totals.items(), key=lambda row: (row[1], row[0]))
    return {"stages": len(totals), "total_bytes": sum(totals.values()),
            "largest": largest[0], "by_stage": dict(sorted(totals.items()))}
