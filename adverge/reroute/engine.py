"""ReRoute engine (Part 333): signals in, typed actions out.

The engine owns no thresholds of its own. It evaluates the declared policies
against observed metrics, applies cooldown and hysteresis, records every
decision, and returns the actions a caller must perform. A metric with no
policy is ignored; it is not guessed at.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional

from adverge.reroute.log import RerouteLog
from adverge.reroute.policies import Policy, PolicySet


@dataclass
class Action:
    policy: str
    action: str
    metric: str
    value: float
    threshold: float
    severity: str
    escalate_to: str = ""
    reason: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {"policy": self.policy, "action": self.action,
                "metric": self.metric, "value": self.value,
                "threshold": self.threshold, "severity": self.severity,
                "escalate_to": self.escalate_to, "reason": self.reason}


@dataclass
class EngineState:
    fired: Dict[str, bool] = field(default_factory=dict)
    last_fired: Dict[str, Optional[float]] = field(default_factory=dict)


class RerouteEngine:
    def __init__(self, policies: PolicySet, *, log: Optional[RerouteLog] = None,
                 clock=time.time):
        self.policies = policies
        self.log = log
        self._clock = clock
        self.state = EngineState()

    def observe(self, metrics: Mapping[str, float],
                *, now: Optional[float] = None) -> List[Action]:
        current = float(now if now is not None else self._clock())
        actions: List[Action] = []
        for metric, raw in metrics.items():
            try:
                value = float(raw)
            except (TypeError, ValueError):
                continue
            for policy in self.policies.for_metric(metric):
                previous = self.state.fired.get(policy.name, False)
                last = self.state.last_fired.get(policy.name)
                if not policy.fires(value, previous=previous, now=current,
                                    last_fired=last):
                    continue
                self.state.fired[policy.name] = True
                self.state.last_fired[policy.name] = current
                severity = ("critical" if value >= policy.threshold
                            else "warning")
                action = Action(policy=policy.name, action=policy.action,
                                metric=metric, value=value,
                                threshold=policy.threshold, severity=severity,
                                escalate_to=policy.escalate_to,
                                reason="%s %.3f crossed %.3f"
                                % (metric, value, policy.threshold))
                actions.append(action)
                if self.log is not None:
                    self.log.append({"kind": "action", **action.as_dict()})
        self._clear(metrics)
        return actions

    def _clear(self, metrics: Mapping[str, float]) -> None:
        """Release a fired policy once the value falls below the release point."""
        for policy in getattr(self.policies, "_policies", []):
            if policy.metric not in metrics:
                continue
            value = float(metrics[policy.metric])
            if value < policy.threshold - policy.hysteresis:
                self.state.fired[policy.name] = False

    def snapshot(self) -> Dict[str, Any]:
        return {"fired": dict(self.state.fired),
                "last_fired": dict(self.state.last_fired)}