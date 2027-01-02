"""Agent health (Part 12.41, Part 33).

Health is computed from observed outcomes, not declared. An agent with no
observations is `unknown`; a failure rate above threshold is `degraded`; three
consecutive failures is `unhealthy` and the agent is excluded from selection
until a success resets it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

DEGRADED_RATE = 0.4
UNHEALTHY_STREAK = 3


@dataclass
class AgentHealth:
    successes: int = 0
    failures: int = 0
    timeouts: int = 0
    streak: int = 0
    last_error: str = ""

    @property
    def attempts(self) -> int:
        return self.successes + self.failures + self.timeouts

    @property
    def failure_rate(self) -> float:
        return round((self.failures + self.timeouts) / self.attempts, 4) \
            if self.attempts else 0.0

    @property
    def state(self) -> str:
        if not self.attempts:
            return "unknown"
        if self.streak >= UNHEALTHY_STREAK:
            return "unhealthy"
        if self.failure_rate >= DEGRADED_RATE:
            return "degraded"
        return "healthy"

    def record(self, *, ok: bool, timeout: bool = False, error: str = "") -> str:
        if ok:
            self.successes += 1
            self.streak = 0
        else:
            self.failures += 1
            self.streak += 1
            self.last_error = error
            if timeout:
                self.timeouts += 1
        return self.state

    def as_dict(self) -> Dict[str, Any]:
        return {"state": self.state, "attempts": self.attempts,
                "successes": self.successes, "failures": self.failures,
                "timeouts": self.timeouts, "failure_rate": self.failure_rate,
                "streak": self.streak, "last_error": self.last_error}


def selectable(agents: Dict[str, AgentHealth]) -> List[str]:
    return sorted(name for name, health in agents.items()
                  if health.state in ("healthy", "unknown"))


def summarise(agents: Dict[str, AgentHealth]) -> Dict[str, Any]:
    counts: Dict[str, int] = {}
    for health in agents.values():
        counts[health.state] = counts.get(health.state, 0) + 1
    return {"agents": len(agents), "by_state": dict(sorted(counts.items())),
            "selectable": selectable(agents)}
