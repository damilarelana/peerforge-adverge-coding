"""Probabilistic verifier (Part 202).

A verdict needs a probability above the accept threshold or below its complement
for reject; the middle band is inconclusive. The thresholds are explicit.
"""
from __future__ import annotations

from typing import Any, Dict


def verify(probability: float, *, accept_at: float = 0.9,
           reject_at: float = 0.1) -> Dict[str, Any]:
    if not 0.0 <= probability <= 1.0:
        raise ValueError("probability must be in [0, 1]")
    if reject_at >= accept_at:
        raise ValueError("reject_at must be below accept_at")
    if probability >= accept_at:
        verdict = "accept"
    elif probability <= reject_at:
        verdict = "reject"
    else:
        verdict = "inconclusive"
    return {"probability": probability, "verdict": verdict,
            "accept_at": accept_at, "reject_at": reject_at}
