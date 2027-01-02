"""Cost aggregation (Part 140).

Sums cost records and counts those without a cost as incomplete. A total never
silently under-reports.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def total(records: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    rows = list(records)
    complete = [row for row in rows if isinstance(row.get("cost_usd"), (int, float))]
    spent = round(sum(float(row["cost_usd"]) for row in complete), 8)
    return {"records": len(rows), "complete": len(complete),
            "incomplete": len(rows) - len(complete), "cost_usd": spent}
