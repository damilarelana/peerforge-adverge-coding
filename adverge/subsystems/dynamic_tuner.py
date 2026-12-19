"""Dynamic parameter tuning (Part 215, Part 236).

Adjusts a bounded parameter from feedback, one step at a time, and records why.
A parameter cannot leave its declared bounds, and a step is only taken when the
feedback names a direction; noise does not move the value.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Knob:
    name: str
    value: float
    low: float
    high: float
    step: float = 1.0

    def __post_init__(self) -> None:
        if self.low > self.high:
            raise ValueError("low must be <= high")
        if self.step <= 0:
            raise ValueError("step must be positive")
        self.value = self.clamp(self.value)

    def clamp(self, value: float) -> float:
        return round(max(self.low, min(self.high, float(value))), 6)

    def nudge(self, direction: int) -> float:
        if direction == 0:
            return self.value
        self.value = self.clamp(self.value + self.step * (1 if direction > 0 else -1))
        return self.value

    def as_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "value": self.value, "low": self.low,
                "high": self.high, "step": self.step}


@dataclass
class Tuner:
    knobs: Dict[str, Knob] = field(default_factory=dict)
    history: List[Dict[str, Any]] = field(default_factory=list)

    def add(self, knob: Knob) -> Knob:
        if knob.name in self.knobs:
            raise ValueError("knob already registered: %s" % knob.name)
        self.knobs[knob.name] = knob
        return knob

    def apply(self, name: str, *, direction: int, reason: str) -> Dict[str, Any]:
        knob = self.knobs.get(name)
        if knob is None:
            raise KeyError("unknown knob: %s" % name)
        if not reason.strip():
            raise ValueError("a change needs a reason")
        before = knob.value
        after = knob.nudge(direction)
        row = {"knob": name, "before": before, "after": after,
               "direction": 1 if direction > 0 else -1 if direction < 0 else 0,
               "reason": reason}
        if after != before:
            self.history.append(row)
        return row

    def values(self) -> Dict[str, float]:
        return {name: knob.value for name, knob in sorted(self.knobs.items())}
