"""Seeded rollout selection (Part 32, Part 35).

Weighted choice among eligible rollouts, seeded so a replay picks the same one.
A disabled or zero-weight rollout is never selected, and the choice records the
weights and the seed that produced it.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional

DEFAULT_SEED = 42


@dataclass(frozen=True)
class Rollout:
    name: str
    weight: float
    enabled: bool = True

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("name is required")
        if self.weight < 0:
            raise ValueError("weight must be non-negative")


def choose(rollouts: List[Rollout], *, seed: int = DEFAULT_SEED) -> Optional[Dict[str, Any]]:
    eligible = [row for row in rollouts if row.enabled and row.weight > 0]
    if not eligible:
        return None
    rng = random.Random(seed)
    total = sum(row.weight for row in eligible)
    ticket = rng.random() * total
    upto = 0.0
    for row in eligible:
        upto += row.weight
        if ticket <= upto:
            return {"selected": row.name, "seed": seed,
                    "weight": row.weight, "total_weight": total,
                    "weights": {item.name: item.weight for item in eligible}}
    return {"selected": eligible[-1].name, "seed": seed,
            "weight": eligible[-1].weight, "total_weight": total,
            "weights": {item.name: item.weight for item in eligible}}


def replay(rollouts: List[Rollout], *, seeds: List[int]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for seed in seeds:
        result = choose(rollouts, seed=seed)
        if result:
            counts[result["selected"]] = counts.get(result["selected"], 0) + 1
    return counts
