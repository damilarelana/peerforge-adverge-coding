"""Inference particle filter (Part 202).

Weights hypotheses by likelihood and resamples deterministically from a seed.
An all-zero likelihood raises rather than producing a uniform guess.
"""
from __future__ import annotations

import random
from typing import Any, Dict, List


def normalize(weights: List[float]) -> List[float]:
    if any(weight < 0 for weight in weights):
        raise ValueError("weights must be non-negative")
    total = sum(weights)
    if total <= 0:
        raise ValueError("no likelihood mass")
    return [round(weight / total, 6) for weight in weights]


def resample(weights: List[float], *, seed: int = 42) -> Dict[str, Any]:
    probs = normalize(weights)
    rng = random.Random(seed)
    cumulative, running = [], 0.0
    for prob in probs:
        running += prob
        cumulative.append(running)
    picks = []
    for _ in range(len(probs)):
        ticket = rng.random()
        for index, edge in enumerate(cumulative):
            if ticket <= edge:
                picks.append(index)
                break
    return {"weights": probs, "picks": picks, "seed": seed}
