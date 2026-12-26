"""Approval manager (Part 283, Part 339).

Holds approvals with actor, scope, and expiry. Approval is fail-closed and a
rejection is final until a new approval names its own reason.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Approval:
    id: str
    action: str
    actor: str
    reason: str
    granted: bool = True
    expires_at: str = ""

    def __post_init__(self) -> None:
        if not all(str(value).strip() for value in (self.id, self.action,
                                                    self.actor, self.reason)):
            raise ValueError("an approval needs id, action, actor, and reason")

    def live(self, *, now: str) -> bool:
        return not self.expires_at or now < self.expires_at


class ApprovalManager:
    def __init__(self) -> None:
        self._rows: List[Approval] = []

    def record(self, approval: Approval) -> Approval:
        self._rows.append(approval)
        return approval

    def decide(self, action: str, *, now: str) -> Dict[str, Any]:
        matches = [row for row in self._rows if row.action == action]
        if not matches:
            return {"allowed": False, "reason": "no approval on record"}
        latest = matches[-1]
        if not latest.live(now=now):
            return {"allowed": False, "reason": "approval expired",
                    "approval": latest.id}
        return {"allowed": latest.granted, "reason": latest.reason,
                "approval": latest.id}
