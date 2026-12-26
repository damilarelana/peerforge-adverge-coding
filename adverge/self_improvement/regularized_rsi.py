"""Regularized RSI (Part 141).

Requires an improvement to clear a margin before it is accepted, and refuses a
change whose sample is below the minimum. The margin is explicit.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Sequence


def evaluate(before: Sequence[float], after: Sequence[float], *,
             margin: float = 0.05, min_samples: int = 3) -> Dict[str, Any]:
    if len(before) < min_samples or len(after) < min_samples:
        return {"accept": False, "reason": "sample below minimum",
                "samples": [len(before), len(after)]}
    delta = round(sum(after) / len(after) - sum(before) / len(before), 6)
    if delta < margin:
        return {"accept": False, "reason": "delta below margin", "delta": delta}
    return {"accept": True, "reason": "cleared margin", "delta": delta,
            "margin": margin}
