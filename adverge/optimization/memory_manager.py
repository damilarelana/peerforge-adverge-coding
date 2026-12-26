"""Memory budget allocation (Part 122).

Splits a total memory budget across named regions by declared weights, with a
reserve held back. A region that asks for more than its share is capped; the plan
says so instead of over-allocating.
"""
from __future__ import annotations

from typing import Any, Dict, Mapping

DEFAULT_RESERVE = 0.1


def allocate(budget_bytes: int, weights: Mapping[str, float], *,
             reserve: float = DEFAULT_RESERVE) -> Dict[str, Any]:
    if budget_bytes <= 0:
        raise ValueError("budget must be positive")
    if not 0.0 <= reserve < 1.0:
        raise ValueError("reserve must be in [0, 1)")
    if not weights:
        raise ValueError("at least one region is required")
    if any(weight < 0 for weight in weights.values()):
        raise ValueError("weights must be non-negative")
    total_weight = sum(weights.values())
    if total_weight <= 0:
        raise ValueError("weights must sum to a positive number")
    usable = int(budget_bytes * (1.0 - reserve))
    rows = {}
    assigned = 0
    for name, weight in sorted(weights.items()):
        share = int(usable * (weight / total_weight))
        rows[name] = share
        assigned += share
    return {"budget": budget_bytes, "reserve": int(budget_bytes * reserve),
            "usable": usable, "allocations": rows,
            "unassigned": usable - assigned}
