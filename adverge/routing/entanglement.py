"""Provider entanglement (Part 125).

Two providers are entangled when their per-round outcomes move together. The
detector reports the correlation and the pairing; it never claims causation, and
too few paired observations are `unknown`.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Tuple

MIN_PAIRS = 5


def correlation(left: List[float], right: List[float]) -> float:
    if len(left) != len(right) or len(left) < 2:
        raise ValueError("need aligned series with at least two points")
    mean_left = sum(left) / len(left)
    mean_right = sum(right) / len(right)
    numerator = sum((a - mean_left) * (b - mean_right) for a, b in zip(left, right))
    denom_left = sum((a - mean_left) ** 2 for a in left) ** 0.5
    denom_right = sum((b - mean_right) ** 2 for b in right) ** 0.5
    if denom_left == 0 or denom_right == 0:
        return 0.0
    return round(numerator / (denom_left * denom_right), 4)


def detect(outcomes: Dict[str, List[float]], *, threshold: float = 0.8) -> Dict[str, Any]:
    if not 0.0 < threshold <= 1.0:
        raise ValueError("threshold must be in (0, 1]")
    names = sorted(outcomes)
    pairs: List[Dict[str, Any]] = []
    unknown: List[Tuple[str, str]] = []
    for index, left in enumerate(names):
        for right in names[index + 1:]:
            a, b = outcomes[left], outcomes[right]
            if len(a) < MIN_PAIRS or len(a) != len(b):
                unknown.append((left, right))
                continue
            score = correlation(a, b)
            if abs(score) >= threshold:
                pairs.append({"left": left, "right": right, "correlation": score})
    return {"providers": len(names), "pairs": pairs,
            "entangled": bool(pairs), "unknown": [list(pair) for pair in unknown]}
