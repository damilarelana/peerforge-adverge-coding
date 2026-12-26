"""Joint expected-value routing (Part 125).

Picks the route with the highest expected value: success probability times task
value minus cost. A route with no observed success probability is not scored as
zero; it is skipped with a reason.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class Route:
    provider: str
    success_rate: float
    cost: float

    def __post_init__(self) -> None:
        if not self.provider.strip():
            raise ValueError("provider is required")
        if not 0.0 <= self.success_rate <= 1.0:
            raise ValueError("success_rate must be in [0, 1]")
        if self.cost < 0:
            raise ValueError("cost must be non-negative")


def expected_value(route: Route, task_value: float) -> float:
    if task_value < 0:
        raise ValueError("task_value must be non-negative")
    return round(route.success_rate * task_value - route.cost, 6)


def choose(routes: List[Route], *, task_value: float = 1.0) -> Dict[str, Any]:
    scored = [{"provider": route.provider,
               "value": expected_value(route, task_value),
               "cost": route.cost} for route in routes]
    scored.sort(key=lambda row: (-row["value"], row["provider"]))
    feasible = [row for row in scored if row["value"] >= 0]
    return {"ranking": scored,
            "chosen": feasible[0]["provider"] if feasible else None,
            "value": feasible[0]["value"] if feasible else 0.0,
            "skipped": [row["provider"] for row in scored if row["value"] < 0]}
