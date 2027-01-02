"""Drift retuning (Part 325).

Proposes a bounded parameter adjustment after drift. The step is limited and the
proposal names the before/after values.
"""
from __future__ import annotations

from typing import Any, Dict


def propose(value: float, *, direction: str, step: float = 0.05,
            low: float = 0.0, high: float = 1.0) -> Dict[str, Any]:
    if direction not in ("up", "down"):
        raise ValueError("direction must be up or down")
    if step <= 0 or low > high:
        raise ValueError("invalid step or bounds")
    target = value + step if direction == "up" else value - step
    target = round(max(low, min(high, target)), 6)
    return {"before": value, "after": target, "changed": target != value,
            "bounded": target in (low, high) and target != value}
