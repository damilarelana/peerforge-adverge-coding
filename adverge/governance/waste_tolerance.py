"""Waste tolerance (Part 339).

Decides whether a run's wasted effort is within its declared tolerance. The
decision reports the ratio; exceeding tolerance is a stop, not a warning.
"""
from __future__ import annotations

from typing import Any, Dict


def assess(wasted_seconds: float, total_seconds: float, *,
           tolerance: float = 0.25) -> Dict[str, Any]:
    if wasted_seconds < 0 or total_seconds <= 0:
        raise ValueError("durations must be positive")
    if wasted_seconds > total_seconds:
        raise ValueError("wasted cannot exceed total")
    if not 0.0 <= tolerance <= 1.0:
        raise ValueError("tolerance must be in [0, 1]")
    ratio = round(wasted_seconds / total_seconds, 4)
    return {"ratio": ratio, "tolerance": tolerance,
            "ok": ratio <= tolerance,
            "verdict": "continue" if ratio <= tolerance else "stop"}
