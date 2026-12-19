"""Change proposals (Part 26).

A proposal states the change, its evidence, and its risk. It cannot be accepted
without evidence, and a high-risk proposal needs an explicit approver.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

RISKS = ("low", "medium", "high")


@dataclass
class Proposal:
    id: str
    change: str
    evidence: List[str] = field(default_factory=list)
    risk: str = "low"
    approver: str = ""

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.change.strip():
            raise ValueError("id and change are required")
        if not self.evidence:
            raise ValueError("a proposal needs evidence")
        if self.risk not in RISKS:
            raise ValueError("unknown risk: %s" % self.risk)

    def acceptable(self) -> Dict[str, Any]:
        if self.risk == "high" and not self.approver.strip():
            return {"ok": False, "reason": "high risk needs an approver"}
        return {"ok": True, "reason": "evidence present"}

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "change": self.change,
                "evidence": list(self.evidence), "risk": self.risk,
                "approver": self.approver, **self.acceptable()}
