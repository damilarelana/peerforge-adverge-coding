"""Session lifecycle (Part 31, Part 33).

A session moves through created -> running -> completed or failed, with pauses
allowed only from running. Transitions are recorded; an illegal transition is
refused instead of being applied and hidden.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

STATES = ("created", "running", "paused", "completed", "failed")
TRANSITIONS = {
    "created": {"running", "failed"},
    "running": {"paused", "completed", "failed"},
    "paused": {"running", "failed"},
    "completed": set(),
    "failed": set(),
}


@dataclass
class Session:
    id: str
    state: str = "created"
    history: List[Dict[str, str]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("session id is required")
        if self.state not in STATES:
            raise ValueError("unknown state: %s" % self.state)
        self.history.append({"from": "", "to": self.state})


@dataclass
class Orchestrator:
    sessions: Dict[str, Session] = field(default_factory=dict)

    def create(self, session_id: str) -> Session:
        if session_id in self.sessions:
            raise ValueError("session exists: %s" % session_id)
        session = Session(session_id)
        self.sessions[session_id] = session
        return session

    def transition(self, session_id: str, target: str, *, reason: str = "") -> Session:
        session = self.sessions.get(session_id)
        if session is None:
            raise KeyError("unknown session: %s" % session_id)
        if target not in STATES:
            raise ValueError("unknown state: %s" % target)
        if target not in TRANSITIONS[session.state]:
            raise ValueError("illegal transition %s -> %s" % (session.state, target))
        session.history.append({"from": session.state, "to": target, "reason": reason})
        session.state = target
        return session

    def active(self) -> List[str]:
        return sorted(session_id for session_id, session in self.sessions.items()
                      if session.state in ("created", "running", "paused"))

    def summary(self) -> Dict[str, Any]:
        counts = {state: 0 for state in STATES}
        for session in self.sessions.values():
            counts[session.state] += 1
        return {"sessions": len(self.sessions), "by_state": counts,
                "active": self.active()}
