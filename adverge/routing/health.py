"""Route health and circuit breakers (Parts 56, 59).

Three states, one transition rule: CLOSED after ``threshold`` consecutive
failures becomes OPEN; OPEN becomes HALF_OPEN after ``cooldown``; a success in
HALF_OPEN closes it, a failure re-opens it. A breaker never reports healthy
without a success.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional

CLOSED = "closed"
OPEN = "open"
HALF_OPEN = "half_open"


@dataclass
class Breaker:
    key: str
    threshold: int = 3
    cooldown_seconds: int = 60
    failures: int = 0
    state: str = CLOSED
    opened_at: Optional[float] = None
    successes: int = 0

    def record(self, ok: bool, *, now: Optional[float] = None) -> str:
        current = float(now if now is not None else time.time())
        if ok:
            self.successes += 1
            self.failures = 0
            self.state = CLOSED
            self.opened_at = None
            return self.state
        self.failures += 1
        if self.failures >= self.threshold:
            self.state = OPEN
            self.opened_at = current
        return self.state

    def allows(self, *, now: Optional[float] = None) -> bool:
        current = float(now if now is not None else time.time())
        if self.state == CLOSED:
            return True
        if self.state == OPEN and self.opened_at is not None \
                and current - self.opened_at >= self.cooldown_seconds:
            self.state = HALF_OPEN
            return True
        return self.state == HALF_OPEN

    def as_dict(self) -> Dict[str, Any]:
        return {"key": self.key, "state": self.state, "failures": self.failures,
                "successes": self.successes, "opened_at": self.opened_at}


class HealthBoard:
    def __init__(self, *, threshold: int = 3, cooldown_seconds: int = 60):
        self.threshold = threshold
        self.cooldown_seconds = cooldown_seconds
        self._breakers: Dict[str, Breaker] = {}

    def breaker(self, key: str) -> Breaker:
        if key not in self._breakers:
            self._breakers[key] = Breaker(key, threshold=self.threshold,
                                          cooldown_seconds=self.cooldown_seconds)
        return self._breakers[key]

    def record(self, key: str, ok: bool, *, now: Optional[float] = None) -> str:
        return self.breaker(key).record(ok, now=now)

    def allows(self, key: str, *, now: Optional[float] = None) -> bool:
        return self.breaker(key).allows(now=now)

    def healthy(self, keys: Iterable[str], *, now: Optional[float] = None) -> List[str]:
        return [key for key in keys if self.allows(key, now=now)]

    def snapshot(self) -> Dict[str, Any]:
        return {key: breaker.as_dict() for key, breaker in sorted(self._breakers.items())}