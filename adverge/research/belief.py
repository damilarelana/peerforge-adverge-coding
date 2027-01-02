"""Belief updates (Part 60).

Bayesian update from a prior and a likelihood, with the evidence reported. A
prior outside (0, 1) is refused rather than clipped.
"""
from __future__ import annotations

from typing import Any, Dict


def update(prior: float, likelihood: float, false_positive: float) -> Dict[str, Any]:
    if not 0.0 < prior < 1.0:
        raise ValueError("prior must be in (0, 1)")
    if not 0.0 <= likelihood <= 1.0 or not 0.0 <= false_positive <= 1.0:
        raise ValueError("likelihoods must be in [0, 1]")
    numerator = likelihood * prior
    evidence = numerator + false_positive * (1.0 - prior)
    posterior = numerator / evidence if evidence else prior
    return {"prior": prior, "posterior": round(posterior, 6),
            "evidence": round(evidence, 6),
            "direction": "up" if posterior > prior else "down" if posterior < prior else "flat"}
