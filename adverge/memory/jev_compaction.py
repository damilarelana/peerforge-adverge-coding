"""JEV compaction (Part 37).

Compacts memory entries by keeping the highest-value ones under a budget. A
dropped entry is counted, never silently lost.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def compact(entries: Iterable[Dict[str, Any]], *, budget: int) -> Dict[str, Any]:
    if budget < 1:
        raise ValueError("budget must be >= 1")
    rows = sorted((dict(row) for row in entries),
                  key=lambda row: (-float(row.get("value", 0.0)), str(row.get("id"))))
    kept = rows[:budget]
    return {"kept": kept, "dropped": len(rows) - len(kept), "budget": budget}
