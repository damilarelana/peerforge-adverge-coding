"""Admissibility (Part 215).

Admits a proposal only when its expected gain exceeds its cost and the gain is
measured. An unmeasured gain is refused, not assumed positive.
"""
from __future__ import annotations

from typing import Any, Dict


def admit(*, gain: float | None, cost: float, provenance: str = "measured") -> Dict[str, Any]:
    if cost < 0:
        raise ValueError("cost must be non-negative")
    if gain is None or provenance != "measured":
        return {"admitted": False, "reason": "gain is not measured"}
    return {"admitted": gain > cost, "gain": gain, "cost": cost,
            "ratio": round(gain / cost, 4) if cost else None}
