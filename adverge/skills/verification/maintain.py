"""Verification skill maintenance (Part 45).

Retires a verification skill after repeated false passes, and keeps it when it
still catches failures. The decision names the counts.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def maintain(outcomes: Iterable[bool], *, minimum: int = 3,
             retire_below: float = 0.5) -> Dict[str, Any]:
    rows = [bool(row) for row in outcomes]
    if len(rows) < minimum:
        return {"state": "unproven", "samples": len(rows)}
    rate = sum(1 for row in rows if row) / len(rows)
    return {"state": "active" if rate >= retire_below else "retire",
            "rate": round(rate, 4), "samples": len(rows)}
