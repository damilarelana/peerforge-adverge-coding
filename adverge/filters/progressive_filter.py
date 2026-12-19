"""Progressive filtering (Part 63).

Filters items in ordered stages; each stage removes items below its threshold and
the removed count is reported per stage.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


def apply(items: Iterable[Dict[str, Any]], *, stages: Iterable[float]) -> Dict[str, Any]:
    rows = [dict(item) for item in items]
    report: List[Dict[str, Any]] = []
    for index, threshold in enumerate(stages):
        before = len(rows)
        rows = [row for row in rows if float(row.get("score", 0.0)) >= float(threshold)]
        report.append({"stage": index + 1, "threshold": float(threshold),
                       "removed": before - len(rows), "kept": len(rows)})
    return {"kept": rows, "stages": report, "count": len(rows)}
