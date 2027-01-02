"""Efficiency targets (Part 215).

Compares an observed value with a declared target and reports the gap. No target
means no verdict, never an implicit pass.
"""
from __future__ import annotations

from typing import Any, Dict


def compare(observed: float, *, target: float | None, higher_is_better: bool = True) -> Dict[str, Any]:
    if target is None:
        return {"verdict": "no_target", "observed": observed}
    if target < 0:
        raise ValueError("target must be non-negative")
    met = observed >= target if higher_is_better else observed <= target
    gap = round(observed - target, 6)
    return {"verdict": "met" if met else "missed", "observed": observed,
            "target": target, "gap": gap}
