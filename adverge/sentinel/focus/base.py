"""Focus Sentinel base shapes (Part 165).

FOCUS-1: a signal never raises; it returns a FocusResult.
FOCUS-5: a result is self-describing (signal id, state, action).

The shapes here are deliberately independent of the window implementation: a
signal receives texts and returns a result, so two window vintages can share it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Protocol, Set, runtime_checkable

from adverge.sentinel.focus.window import terms

STATES = ("ALIGNED", "TANGENTIAL", "DRIFTED")
ACTIONS = ("none", "log", "redirect", "kill")


@dataclass(frozen=True)
class FocusResult:
    signal_id: str
    state: str
    action: str
    similarity: float = 1.0
    sustained_events: int = 0
    evidence: Dict[str, Any] = field(default_factory=dict)
    message: str = ""
    advisory: bool = False

    def __post_init__(self) -> None:
        if self.state not in STATES:
            raise ValueError("unknown focus state: %s" % self.state)
        if self.action not in ACTIONS:
            raise ValueError("unknown focus action: %s" % self.action)
        if not 0.0 <= float(self.similarity) <= 1.0:
            raise ValueError("similarity must be in [0, 1]")
        if self.advisory and self.action in ("redirect", "kill"):
            raise ValueError("an advisory signal cannot redirect or kill")

    def as_dict(self) -> Dict[str, Any]:
        return {"signal_id": self.signal_id, "state": self.state,
                "action": self.action, "similarity": round(self.similarity, 4),
                "sustained_events": self.sustained_events,
                "evidence": dict(self.evidence), "message": self.message,
                "advisory": self.advisory}


@dataclass(frozen=True)
class PlanAnchor:
    keywords: frozenset
    description: str = ""

    def __post_init__(self) -> None:
        if not self.keywords:
            raise ValueError("an anchor needs at least one keyword")

    def similarity(self, text: str) -> float:
        other = terms(text or "")
        if not other:
            return 0.0
        return round(len(set(self.keywords) & other) / len(set(self.keywords)), 4)


@dataclass(frozen=True)
class ExplorationIntent:
    reason: str
    event_index: int
    ttl_events: int = 30

    def __post_init__(self) -> None:
        if not self.reason.strip():
            raise ValueError("an exploration intent needs a reason")
        if self.event_index < 0 or self.ttl_events < 1:
            raise ValueError("event_index must be >= 0 and ttl_events >= 1")

    def active_at(self, index: int) -> bool:
        return self.event_index <= index < self.event_index + self.ttl_events


@runtime_checkable
class FocusSignal(Protocol):
    id: str
    description: str
    action: str

    def observe(self, texts, anchor: PlanAnchor,
                intent: "ExplorationIntent | None" = None) -> FocusResult:
        ...
