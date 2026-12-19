"""Attribution decomposition (Part 345).

A quality delta is only useful if its parts add up. This module splits a total
delta across weighted factors, refuses weights that do not sum to one, and
reports the residual explicitly instead of hiding it in rounding.
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping

TOLERANCE = 1e-6


class WeightError(ValueError):
    """Factor weights do not form a partition of the total."""


def decompose(total_delta: float, weights: Mapping[str, float],
              *, require_partition: bool = True) -> Dict[str, Any]:
    total = float(total_delta)
    if not weights:
        raise WeightError("at least one factor is required")
    if any(weight < 0 for weight in weights.values()):
        raise WeightError("weights must be non-negative")
    weight_sum = sum(float(weight) for weight in weights.values())
    if require_partition and abs(weight_sum - 1.0) > TOLERANCE:
        raise WeightError("weights sum to %.9f, expected 1.0" % weight_sum)
    contributions: List[Dict[str, Any]] = []
    for name, weight in sorted(weights.items()):
        value = round(total * float(weight), 6)
        contributions.append({"factor": name, "weight": float(weight),
                              "contribution": value})
    attributed = round(sum(row["contribution"] for row in contributions), 6)
    return {"total": total, "weight_sum": round(weight_sum, 9),
            "attributed": attributed, "residual": round(total - attributed, 6),
            "contributions": contributions}


def ranked(report: Mapping[str, Any]) -> List[Dict[str, Any]]:
    return sorted(report["contributions"],
                  key=lambda row: (-abs(row["contribution"]), row["factor"]))


def compare(before: Mapping[str, float], after: Mapping[str, float]) -> Dict[str, Any]:
    """Per-factor delta between two measurement maps; missing keys fail closed."""
    keys = sorted(set(before) | set(after))
    deltas = {}
    for key in keys:
        if key not in before or key not in after:
            deltas[key] = None
        else:
            deltas[key] = round(float(after[key]) - float(before[key]), 6)
    return {"deltas": deltas, "observed": sum(1 for value in deltas.values()
                                              if value is not None)}