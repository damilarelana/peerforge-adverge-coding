"""Resampling (Part 202).

Draws N indices from declared weights with a seed, so a replay is identical. An
empty weight vector raises.
"""
from __future__ import annotations

import random
from typing import Any, Dict, List


def draw(weights: List[float], *, count: int, seed: int = 42) -> Dict[str, Any]:
    if count < 0:
        raise ValueError("count must be non-negative")
    if not weights:
        raise ValueError("weights are required")
    if any(weight < 0 for weight in weights):
        raise ValueError("weights must be non-negative")
    total = sum(weights)
    if total <= 0:
        raise ValueError("no weight mass")
    rng = random.Random(seed)
    edges, running = [], 0.0
    for weight in weights:
        running += weight / total
        edges.append(running)
    picks: List[int] = []
    for _ in range(count):
        ticket = rng.random()
        for index, edge in enumerate(edges):
            if ticket <= edge:
                picks.append(index)
                break
    return {"picks": picks, "count": len(picks), "seed": seed}
