"""SLO evaluation (Part 131).

Compares measured latency to a target and reports the error budget consumed. A
missing target is refused; there is no default SLO.
"""
from __future__ import annotations

from typing import Any, Dict


def evaluate(observed_ms: float, *, target_ms: float, budget_ms: float) -> Dict[str, Any]:
    if target_ms <= 0 or budget_ms < 0:
        raise ValueError("target must be positive and budget non-negative")
    if observed_ms < 0:
        raise ValueError("observed must be non-negative")
    over = max(0.0, observed_ms - target_ms)
    ratio = round(over / budget_ms, 4) if budget_ms else float(over > 0)
    return {"met": observed_ms <= target_ms, "over_ms": round(over, 4),
            "budget_consumed": ratio,
            "state": "ok" if observed_ms <= target_ms else
                     "burning" if ratio < 1 else "exhausted"}
