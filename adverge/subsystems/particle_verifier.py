"""Particle-based verification (Part 30, Part 202).

A claim is supported when enough weighted particles agree with it. The verdict
is `supported`, `refuted`, or `inconclusive`; too few effective particles is
inconclusive, never supported.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Tuple


def verify(particles: Iterable[Tuple[str, float]], *, claim: str,
           threshold: float = 0.7, min_effective: int = 3) -> Dict[str, Any]:
    rows = [(str(hypothesis), float(weight)) for hypothesis, weight in particles]
    total = sum(weight for _, weight in rows if weight > 0)
    if total <= 0:
        return {"verdict": "inconclusive", "support": 0.0, "reason": "no weight"}
    support = sum(weight for hypothesis, weight in rows
                  if hypothesis == claim and weight > 0) / total
    effective = sum(1 for _, weight in rows if weight > 0)
    if effective < min_effective:
        return {"verdict": "inconclusive", "support": round(support, 4),
                "effective": effective,
                "reason": "fewer than %d effective particles" % min_effective}
    verdict = ("supported" if support >= threshold else
               "refuted" if support < 1.0 - threshold else "inconclusive")
    return {"verdict": verdict, "support": round(support, 4),
            "effective": effective, "threshold": threshold,
            "reason": "support %0.2f vs threshold %0.2f" % (support, threshold)}
