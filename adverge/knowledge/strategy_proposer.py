"""Strategy proposals (Part 43).

Proposals are derived from observed patterns, not invented: a supported pattern
with a high success rate becomes a concrete step list built from the pattern's
own recorded actions. With no pattern, there is no proposal.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional


@dataclass
class Proposal:
    id: str
    basis: str
    steps: List[str]
    confidence: float
    state: str = "candidate"

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "basis": self.basis, "steps": self.steps,
                "confidence": self.confidence, "state": self.state}


def propose(patterns: Iterable[Mapping[str, Any]], *,
            minimum_support: float = 0.6,
            minimum_attempts: int = 3) -> List[Proposal]:
    proposals: List[Proposal] = []
    for pattern in patterns:
        support = float(pattern.get("support", pattern.get("support_strength", 0.0)))
        attempts = int(pattern.get("attempts", 0))
        if support < minimum_support or attempts < minimum_attempts:
            continue
        actions = [str(step) for step in (pattern.get("steps") or []) if str(step).strip()]
        if not actions:
            continue
        proposals.append(Proposal(
            id="strategy-" + str(pattern.get("id", "unknown")),
            basis="%s (%d/%d)" % (pattern.get("id"), int(round(support * attempts)),
                                  attempts),
            steps=actions[:10], confidence=round(support, 4)))
    return sorted(proposals, key=lambda row: (-row.confidence, row.id))
