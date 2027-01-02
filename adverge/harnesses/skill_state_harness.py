"""Skill state harness (Part 138).

Tracks a skill's state across steps and reports illegal transitions. The state
list is explicit; an unknown state is refused.
"""
from __future__ import annotations

from typing import Any, Dict, List

STATES = ("idle", "loading", "ready", "running", "done", "failed")
EDGES = {"idle": {"loading"}, "loading": {"ready", "failed"},
         "ready": {"running", "failed"}, "running": {"done", "failed"},
         "done": set(), "failed": {"idle"}}


class SkillState:
    def __init__(self) -> None:
        self.state = "idle"
        self.history: List[str] = ["idle"]

    def move(self, target: str) -> str:
        if target not in EDGES[self.state]:
            raise ValueError("illegal transition %s -> %s" % (self.state, target))
        self.state = target
        self.history.append(target)
        return target

    def snapshot(self) -> Dict[str, Any]:
        return {"state": self.state, "history": list(self.history)}
