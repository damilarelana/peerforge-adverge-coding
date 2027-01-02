"""Run state machine (Part 8, Part 72).

States advance one legal edge at a time; every transition is recorded with its
reason. An illegal transition raises, and a terminal state accepts nothing.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

STATES = ("new", "generating", "critiquing", "revising", "verifying",
          "promoting", "done", "failed")
EDGES = {
    "new": {"generating", "failed"},
    "generating": {"critiquing", "failed"},
    "critiquing": {"revising", "failed"},
    "revising": {"verifying", "failed"},
    "verifying": {"promoting", "failed"},
    "promoting": {"done", "failed"},
    "done": set(), "failed": set(),
}


@dataclass
class RunState:
    state: str = "new"
    history: List[Dict[str, str]] = field(default_factory=list)

    def move(self, target: str, *, reason: str = "") -> str:
        if target not in STATES:
            raise ValueError("unknown state: %s" % target)
        if target not in EDGES[self.state]:
            raise ValueError("illegal transition %s -> %s" % (self.state, target))
        self.history.append({"from": self.state, "to": target, "reason": reason})
        self.state = target
        return self.state

    def terminal(self) -> bool:
        return self.state in ("done", "failed")
