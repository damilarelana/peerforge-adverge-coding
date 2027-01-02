"""Promotion gate (Part 9.2, Part 35).

A draft becomes an artifact only when every gate passes: verification ran and
passed, the referee approved, and there are no unresolved high objections. The
receipt says which gate decided.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Mapping

GATES = ("verification", "referee", "objections", "critics")


@dataclass(frozen=True)
class Promotion:
    allowed: bool
    gate: str
    reason: str
    artifact: Dict[str, Any]

    def as_dict(self) -> Dict[str, Any]:
        return {"allowed": self.allowed, "gate": self.gate,
                "reason": self.reason, "artifact": self.artifact}


def evaluate(draft: Mapping[str, Any], *, min_critics: int = 2) -> Promotion:
    verification = draft.get("verification") or {}
    if not verification.get("ok"):
        return Promotion(False, "verification", "verification did not pass",
                         {"draft_id": draft.get("id")})
    referee = draft.get("referee") or {}
    if referee.get("verdict") != "approve":
        return Promotion(False, "referee",
                         referee.get("reason", "referee did not approve"),
                         {"draft_id": draft.get("id")})
    objections = draft.get("objections") or []
    high = [row for row in objections if str(row.get("severity")) == "high"]
    if high:
        return Promotion(False, "objections", "unresolved high objections",
                         {"draft_id": draft.get("id"),
                          "high": [row.get("problem") for row in high]})
    critics = draft.get("critics") or []
    if len(critics) < min_critics:
        return Promotion(False, "critics",
                         "fewer than %d critics" % min_critics,
                         {"draft_id": draft.get("id")})
    return Promotion(True, "all", "all gates passed",
                     {"draft_id": draft.get("id"),
                      "content": draft.get("content", ""),
                      "critics": len(critics)})
