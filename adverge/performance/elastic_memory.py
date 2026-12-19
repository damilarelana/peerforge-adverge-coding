"""Elastic memory budget (Part 122).

Grows or shrinks a budget within bounds from observed pressure. A budget cannot
leave its declared floor or ceiling.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class ElasticBudget:
    value: int = 1024
    low: int = 256
    high: int = 8192
    step: int = 128

    def __post_init__(self) -> None:
        if self.low > self.high or self.step < 1:
            raise ValueError("invalid bounds or step")
        self.value = self.clamp(self.value)

    def clamp(self, value: int) -> int:
        return max(self.low, min(self.high, int(value)))

    def adjust(self, *, pressure: float) -> Dict[str, Any]:
        direction = 1 if pressure > 0.8 else -1 if pressure < 0.4 else 0
        before = self.value
        self.value = self.clamp(self.value + direction * self.step)
        return {"before": before, "after": self.value,
                "changed": before != self.value, "direction": direction}
