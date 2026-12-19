"""Unknown tracking across rounds (Part 60).

Maintains the set of open unknowns and closes them only with evidence. A closed
unknown without a probe result is refused, and progress is the number that closed
with evidence, not the number that was touched.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Set


@dataclass
class Tracked:
    id: str
    question: str
    open: bool = True
    evidence: str = ""


class UnknownTracker:
    def __init__(self) -> None:
        self._items: Dict[str, Tracked] = {}
        self.history: List[Dict[str, Any]] = []

    def add(self, unknown_id: str, question: str) -> Tracked:
        if unknown_id in self._items:
            raise ValueError("unknown already tracked: %s" % unknown_id)
        item = Tracked(unknown_id, question)
        self._items[unknown_id] = item
        return item

    def close(self, unknown_id: str, *, evidence: str) -> Tracked:
        item = self._items.get(unknown_id)
        if item is None:
            raise KeyError("unknown not tracked: %s" % unknown_id)
        if not str(evidence).strip():
            raise ValueError("closing an unknown needs evidence")
        item.open = False
        item.evidence = str(evidence)[:300]
        self.history.append({"id": unknown_id, "evidence": item.evidence})
        return item

    def open_items(self) -> List[Dict[str, Any]]:
        return [{"id": item.id, "question": item.question}
                for item in self._items.values() if item.open]

    def summary(self) -> Dict[str, Any]:
        total = len(self._items)
        closed = total - len(self.open_items())
        return {"total": total, "closed": closed, "open": total - closed,
                "closed_with_evidence": len(self.history)}
