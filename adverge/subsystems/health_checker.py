"""Agent health and fallback (Part 56, Part 348).

Health is per agent and per failure kind: a timeout and a bad answer are not the
same failure. An agent that keeps failing is circuit-broken; fallback picks the
first healthy candidate in the declared order, never an undeclared one.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional

STATES = ("closed", "open", "half_open")


@dataclass
class Health:
    agent_id: str
    failures: int = 0
    successes: int = 0
    state: str = "closed"
    opened_at: Optional[float] = None
    last_failure: str = ""
    by_kind: Dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        return {"agent_id": self.agent_id, "state": self.state,
                "failures": self.failures, "successes": self.successes,
                "last_failure": self.last_failure,
                "by_kind": dict(sorted(self.by_kind.items()))}


class HealthChecker:
    def __init__(self, *, failure_threshold: int = 3,
                 cooldown_seconds: float = 60.0, clock=time.time):
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be >= 1")
        self.failure_threshold = failure_threshold
        self.cooldown = float(cooldown_seconds)
        self._clock = clock
        self._health: Dict[str, Health] = {}

    def health(self, agent_id: str) -> Health:
        return self._health.setdefault(str(agent_id), Health(str(agent_id)))

    def record(self, agent_id: str, ok: bool, *, kind: str = "",
               now: Optional[float] = None) -> str:
        current = float(now if now is not None else self._clock())
        record = self.health(agent_id)
        if ok:
            record.successes += 1
            record.failures = 0
            record.state = "closed"
            record.opened_at = None
            return record.state
        record.failures += 1
        record.last_failure = kind or "unknown"
        record.by_kind[record.last_failure] = record.by_kind.get(record.last_failure, 0) + 1
        if record.failures >= self.failure_threshold:
            record.state = "open"
            record.opened_at = current
        return record.state

    def healthy(self, agent_id: str, *, now: Optional[float] = None) -> bool:
        record = self.health(agent_id)
        current = float(now if now is not None else self._clock())
        if record.state == "closed":
            return True
        if record.state == "open" and record.opened_at is not None \
                and current - record.opened_at >= self.cooldown:
            record.state = "half_open"
            return True
        return record.state == "half_open"

    def fallback(self, candidates: Iterable[str], *,
                 now: Optional[float] = None) -> Optional[str]:
        for candidate in candidates:
            if self.healthy(candidate, now=now):
                return str(candidate)
        return None

    def snapshot(self) -> Dict[str, Any]:
        return {key: record.as_dict() for key, record in sorted(self._health.items())}