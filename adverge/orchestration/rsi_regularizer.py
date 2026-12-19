"""RSI regularization (Part 141).

Dampens a proposed step by a factor and bounds it. A step of zero is reported as
no change rather than an improvement.
"""
from __future__ import annotations

from typing import Any, Dict


def regularize(step: float, *, damping: float = 0.5,
               low: float = -0.2, high: float = 0.2) -> Dict[str, Any]:
    if not 0.0 < damping <= 1.0:
        raise ValueError("damping must be in (0, 1]")
    if low > high:
        raise ValueError("low must be <= high")
    applied = round(max(low, min(high, step * damping)), 6)
    return {"proposed": step, "applied": applied, "changed": applied != 0.0,
            "clamped": applied != round(step * damping, 6)}
