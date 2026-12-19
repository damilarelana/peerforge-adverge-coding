"""Exploration budget (Part 60).

Allocates a probe count across unknowns, proportional to impact and bounded by a
total. Unallocated probes are reported, not dropped.
"""
from __future__ import annotations

from typing import Any, Dict, Mapping


def allocate(unknowns: Mapping[str, float], *, budget: int) -> Dict[str, Any]:
    if budget < 1:
        raise ValueError("budget must be >= 1")
    total_impact = sum(value for value in unknowns.values() if value > 0)
    if total_impact <= 0:
        return {"allocation": {}, "unallocated": budget}
    allocation = {}
    used = 0
    for name, impact in sorted(unknowns.items()):
        if impact <= 0:
            allocation[name] = 0
            continue
        share = max(0, int(budget * impact / total_impact))
        allocation[name] = share
        used += share
    return {"allocation": allocation, "unallocated": budget - used}
