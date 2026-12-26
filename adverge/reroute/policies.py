"""Routing policies (Part 333): threshold, action, cooldown, hysteresis.

A policy is data. It never fires twice inside its cooldown, and it does not
flap: leaving a state requires the value to fall below ``threshold -
hysteresis``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional

ACTIONS = ("notify", "retry", "escalate", "abort")


@dataclass
class Policy:
    name: str
    metric: str
    threshold: float
    action: str = "escalate"
    warning_ratio: float = 0.75
    cooldown_seconds: int = 300
    hysteresis: float = 0.05
    escalate_to: str = ""
    enabled: bool = True

    def __post_init__(self) -> None:
        if self.action not in ACTIONS:
            raise ValueError("unknown action: %r" % self.action)
        if self.cooldown_seconds < 0:
            raise ValueError("cooldown must be non-negative")
        if self.hysteresis < 0:
            raise ValueError("hysteresis must be non-negative")

    @classmethod
    def from_row(cls, row: Mapping[str, Any]) -> "Policy":
        return cls(name=str(row["name"]), metric=str(row["metric"]),
                   threshold=float(row["threshold"]),
                   action=str(row.get("action", "escalate")),
                   warning_ratio=float(row.get("warning_ratio", 0.75)),
                   cooldown_seconds=int(row.get("cooldown_seconds", 300)),
                   hysteresis=float(row.get("hysteresis", 0.05)),
                   escalate_to=str(row.get("escalate_to", "")),
                   enabled=bool(row.get("enabled", True)))

    def fires(self, value: float, *, previous: bool, now: float,
              last_fired: Optional[float]) -> bool:
        if not self.enabled:
            return False
        if previous:
            # Stay fired until the value drops below the release point.
            if value > self.threshold - self.hysteresis:
                return last_fired is None or (now - last_fired) >= self.cooldown_seconds
            return False
        if value < self.threshold:
            return False
        if last_fired is not None and (now - last_fired) < self.cooldown_seconds:
            return False
        return True


class PolicySet:
    def __init__(self, policies: Iterable[Policy] = ()):
        self._policies: List[Policy] = list(policies)

    @classmethod
    def from_rows(cls, rows: Iterable[Mapping[str, Any]]) -> "PolicySet":
        return cls(Policy.from_row(row) for row in rows)

    def get(self, name: str) -> Optional[Policy]:
        for policy in self._policies:
            if policy.name == name:
                return policy
        return None

    def for_metric(self, metric: str) -> List[Policy]:
        return [policy for policy in self._policies if policy.metric == metric]

    def names(self) -> List[str]:
        return [policy.name for policy in self._policies]

    def as_rows(self) -> List[Dict[str, Any]]:
        return [policy.__dict__.copy() for policy in self._policies]