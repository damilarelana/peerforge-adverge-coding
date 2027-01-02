"""Support-adjusted routing score (Part 125).

A provider's observed success rate is shrunk toward a prior in proportion to how
little data it has, so a provider with one lucky call does not outrank one with a
hundred good calls (Wilson-style shrinkage).
"""
from __future__ import annotations

from typing import Any, Dict, Mapping

PRIOR_RATE = 0.5
PRIOR_WEIGHT = 10.0


def adjusted(successes: int, attempts: int, *,
             prior_rate: float = PRIOR_RATE,
             prior_weight: float = PRIOR_WEIGHT) -> float:
    if attempts < 0 or successes < 0 or successes > attempts:
        raise ValueError("successes must be between 0 and attempts")
    if prior_weight < 0:
        raise ValueError("prior_weight must be non-negative")
    return round((successes + prior_rate * prior_weight)
                 / (attempts + prior_weight), 4)


def rank(rows: Mapping[str, Mapping[str, int]]) -> Dict[str, Any]:
    scored = {name: adjusted(int(row.get("successes", 0)), int(row.get("attempts", 0)))
              for name, row in rows.items()}
    ordered = sorted(scored.items(), key=lambda pair: (-pair[1], pair[0]))
    return {"scores": dict(ordered), "best": ordered[0][0] if ordered else None}
