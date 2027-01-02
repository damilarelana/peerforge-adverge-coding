"""Drift detection (Part 325).

Compares a baseline mean to recent samples and flags drift past a tolerance. Too
few recent samples is `insufficient`, not stable.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def detect(baseline: Iterable[float], recent: Iterable[float], *,
           tolerance: float = 0.1, minimum: int = 3) -> Dict[str, Any]:
    if tolerance < 0:
        raise ValueError("tolerance must be non-negative")
    base, rows = list(baseline), list(recent)
    if len(base) < minimum or len(rows) < minimum:
        return {"state": "insufficient", "baseline": len(base), "recent": len(rows)}
    base_mean = sum(base) / len(base)
    recent_mean = sum(rows) / len(rows)
    delta = abs(recent_mean - base_mean)
    ratio = delta / abs(base_mean) if base_mean else float("inf")
    return {"state": "drifting" if ratio > tolerance else "stable",
            "baseline_mean": round(base_mean, 6),
            "recent_mean": round(recent_mean, 6), "ratio": round(ratio, 4)}
