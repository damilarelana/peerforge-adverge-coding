"""Failure review (Part 39, Part 141).

Turns a failure into a review item with a category and a required next action.
A failure without a next action is reported as unreviewed, not closed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class Review:
    failure_id: str
    category: str
    action: str = ""
    notes: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.failure_id.strip() or not self.category.strip():
            raise ValueError("failure_id and category are required")

    @property
    def closed(self) -> bool:
        return bool(self.action.strip())

    def as_dict(self) -> Dict[str, Any]:
        return {"failure_id": self.failure_id, "category": self.category,
                "action": self.action, "closed": self.closed,
                "notes": list(self.notes)}


def summarise(reviews: List[Review]) -> Dict[str, Any]:
    return {"reviews": len(reviews),
            "closed": sum(1 for row in reviews if row.closed),
            "unreviewed": [row.failure_id for row in reviews if not row.closed]}
