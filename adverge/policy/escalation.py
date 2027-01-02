"""Escalation ladder (Part 333, Part 231).

When a step fails, the system does not jump straight to a human. It retries,
then reroutes, then asks. Each rung has its own attempt budget, and the ladder
is terminal once the human rung is exhausted — it does not loop forever.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

RUNGS = ("retry", "reroute", "human")
TERMINAL = "abort"


@dataclass
class Ladder:
    rungs: tuple[str, ...] = RUNGS
    max_attempts: int = 2
    run: int = 0
    history: List[Dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if not self.rungs:
            raise ValueError("at least one rung is required")

    def current(self) -> str:
        return self.rungs[min(self.run, len(self.rungs) - 1)]

    def next(self, reason: str = "") -> Dict[str, Any]:
        if self.run >= len(self.rungs):
            decision = {"rung": TERMINAL, "attempt": 0, "terminal": True,
                        "reason": reason or "ladder exhausted"}
            self.history.append(decision)
            return decision
        rung = self.current()
        attempts = sum(1 for row in self.history if row.get("rung") == rung)
        attempts += 1
        exhausted = attempts >= self.max_attempts
        decision = {"rung": rung, "attempt": attempts,
                    "terminal": False, "reason": reason,
                    "exhausted": exhausted}
        self.history.append(decision)
        if exhausted:
            self.run += 1
        return decision

    def reset(self) -> None:
        self.run = 0
        self.history.clear()

    def as_dict(self) -> Dict[str, Any]:
        return {"rungs": list(self.rungs), "current": self.current(),
                "run": self.run, "history": self.history}


def classify_failure(reason: str) -> str:
    """Map a failure reason to the first rung worth trying."""
    lowered = (reason or "").lower()
    if "timeout" in lowered or "rate" in lowered or "temporary" in lowered:
        return "retry"
    if "route" in lowered or "provider" in lowered or "model" in lowered:
        return "reroute"
    return "human"