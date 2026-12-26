"""Membership service (Part 283).

Joins the policy to a ledger so admissions are recorded. A refused candidate is
recorded too, with the reason.
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping


class MembershipService:
    def __init__(self, policy):
        self.policy = policy
        self.history: List[Dict[str, Any]] = []

    def apply(self, candidate: Mapping[str, Any]) -> Dict[str, Any]:
        decision = dict(self.policy.evaluate(candidate))
        decision["candidate"] = candidate.get("id")
        self.history.append(decision)
        return decision

    def admitted(self) -> List[str]:
        return [row["candidate"] for row in self.history if row["admitted"]]
