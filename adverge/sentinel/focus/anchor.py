"""Goal anchor (Part 325).

The anchor is the goal vocabulary fixed at run start. It does not move when the
agent drifts; otherwise the drift would redefine its own baseline.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Set

from adverge.sentinel.focus.window import terms


class Anchor:
    def __init__(self, goal: str):
        self.goal = str(goal or "").strip()
        self.terms: Set[str] = terms(self.goal)
        if not self.terms:
            raise ValueError("goal has no content terms")

    def similarity(self, text: str) -> float:
        row = terms(text)
        if not row:
            return 0.0
        return round(len(self.terms & row) / len(self.terms), 4)

    def missing(self, text: str) -> List[str]:
        return sorted(self.terms - terms(text))

    def on_track(self, text: str, *, threshold: float = 0.3) -> bool:
        return self.similarity(text) >= threshold

    def as_dict(self) -> Dict[str, Any]:
        return {"goal": self.goal, "terms": sorted(self.terms)}