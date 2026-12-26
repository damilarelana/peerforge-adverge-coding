"""Routing weight tuning (Part 125, Part 236).

Nudges a provider's routing weight from observed outcomes, clamped to declared
bounds. A no-op nudge is not recorded; every recorded change carries the event
that caused it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class Weight:
    provider: str
    value: float
    low: float = 0.0
    high: float = 1.0
    step: float = 0.05

    def __post_init__(self) -> None:
        if self.low > self.high:
            raise ValueError("low must be <= high")
        if self.step <= 0:
            raise ValueError("step must be positive")
        self.value = round(max(self.low, min(self.high, self.value)), 6)


@dataclass
class RoutingTuner:
    weights: Dict[str, Weight] = field(default_factory=dict)
    history: List[Dict[str, Any]] = field(default_factory=list)

    def add(self, weight: Weight) -> Weight:
        if weight.provider in self.weights:
            raise ValueError("provider already tuned: %s" % weight.provider)
        self.weights[weight.provider] = weight
        return weight

    def observe(self, provider: str, *, success: bool, note: str = "") -> Dict[str, Any]:
        weight = self.weights.get(provider)
        if weight is None:
            raise KeyError("unknown provider: %s" % provider)
        before = weight.value
        step = weight.step if success else -weight.step
        weight.value = round(max(weight.low, min(weight.high, before + step)), 6)
        row = {"provider": provider, "before": before, "after": weight.value,
               "success": success, "note": note}
        if weight.value != before:
            self.history.append(row)
        return row

    def values(self) -> Dict[str, float]:
        return {name: weight.value for name, weight in sorted(self.weights.items())}
