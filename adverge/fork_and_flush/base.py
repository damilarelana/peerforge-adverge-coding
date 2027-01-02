"""Fork base (Part 325).

A fork is a named branch of a parent state with a budget and a reason. A fork
without a reason is refused: a branch nobody can explain cannot be reviewed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class Fork:
    id: str
    parent: str
    reason: str
    budget_usd: float = 1.0
    state: str = "open"

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.parent.strip() or not self.reason.strip():
            raise ValueError("id, parent, and reason are required")
        if self.budget_usd <= 0:
            raise ValueError("budget must be positive")

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "parent": self.parent, "reason": self.reason,
                "budget_usd": self.budget_usd, "state": self.state}
