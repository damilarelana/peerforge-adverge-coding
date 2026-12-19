"""Failure rerouting (Part 33, Part 125).

Chooses an alternate provider after a failure, skipping the failed one and any
provider over budget. No eligible alternate returns `None` with the reason;
it does not silently retry the same route.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


def reroute(failed: str, candidates: Iterable[Dict[str, Any]], *,
            budget: float) -> Dict[str, Any]:
    rows = [dict(row) for row in candidates if row.get("provider") != failed]
    eligible = [row for row in rows
                if float(row.get("cost", 0.0)) <= budget
                and row.get("available", True) is not False]
    eligible.sort(key=lambda row: (float(row.get("cost", 0.0)),
                                   str(row.get("provider", ""))))
    if not eligible:
        return {"chosen": None, "reason": "no eligible alternate",
                "skipped": [str(row.get("provider")) for row in rows]}
    return {"chosen": str(eligible[0]["provider"]),
            "cost": float(eligible[0].get("cost", 0.0)),
            "reason": "cheapest eligible alternate"}
