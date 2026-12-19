"""Convergent review (Part 9.2).

Tracks objections across rounds and decides whether review converged: no new
high objection and no growth in the unresolved set. A shrinking set is progress;
a set that changes identity every round is churn, not convergence.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Set


@dataclass
class ReviewState:
    rounds: List[Dict[str, Any]] = field(default_factory=list)

    def observe(self, round_index: int, objections: List[Mapping[str, Any]],
                *, verification_ok: bool) -> Dict[str, Any]:
        ids = {str(row.get("id") or row.get("problem")) for row in objections}
        high = {key for key, row in zip(ids, objections)
                if str(row.get("severity")) == "high"}
        previous = self.rounds[-1] if self.rounds else None
        new = ids - set(previous["ids"]) if previous else ids
        self.rounds.append({"round": round_index, "ids": sorted(ids),
                            "high": sorted(high), "new": sorted(new),
                            "verification_ok": verification_ok})
        converged = verification_ok and not high and not new and bool(self.rounds)
        churn = bool(previous) and not new and not high and not verification_ok
        return {"round": round_index, "open": len(ids), "high": len(high),
                "new": sorted(new), "converged": converged,
                "churn": churn, "state": "converged" if converged else
                "churn" if churn else "progress" if previous and
                len(ids) < len(previous["ids"]) else "open"}

    def summary(self) -> Dict[str, Any]:
        return {"rounds": len(self.rounds),
                "last": self.rounds[-1] if self.rounds else None}
