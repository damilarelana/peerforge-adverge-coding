"""Performance orchestration (Part 122).

Chooses the stage runner with the lowest declared cost that meets the deadline.
No eligible runner returns None with the reason, not the fastest guess.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def choose(runners: Iterable[Mapping[str, Any]], *, deadline_seconds: float) -> Dict[str, Any]:
    if deadline_seconds <= 0:
        raise ValueError("deadline must be positive")
    rows = [dict(row) for row in runners
            if float(row.get("expected_seconds", float("inf"))) <= deadline_seconds]
    if not rows:
        return {"chosen": None, "reason": "no runner meets the deadline"}
    rows.sort(key=lambda row: (float(row.get("cost", 0.0)), str(row.get("id"))))
    return {"chosen": rows[0]["id"], "cost": rows[0].get("cost"),
            "deadline_seconds": deadline_seconds}
