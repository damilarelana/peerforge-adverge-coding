"""RSI regularizers (Part 141).

Damping and clipping helpers. A zero damping factor is refused: it would make a
step invisible while still reporting progress.
"""
from __future__ import annotations

from typing import Any, Dict


def damp(step: float, *, factor: float = 0.5) -> float:
    if not 0.0 < factor <= 1.0:
        raise ValueError("factor must be in (0, 1]")
    return round(float(step) * factor, 6)


def clip(value: float, *, low: float, high: float) -> Dict[str, Any]:
    if low > high:
        raise ValueError("low must be <= high")
    clipped = max(low, min(high, float(value)))
    return {"value": round(clipped, 6), "clipped": clipped != value}


def apply(step: float, *, factor: float = 0.5, low: float = -0.2,
          high: float = 0.2) -> Dict[str, Any]:
    clamped = clip(damp(step, factor=factor), low=low, high=high)
    return {"proposed": step, "applied": clamped["value"],
            "changed": clamped["value"] != 0.0, "clipped": clamped["clipped"]}
