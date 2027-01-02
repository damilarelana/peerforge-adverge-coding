"""Decision primitives (Part 34).

A verdict is one of accept/reject/defer, with a reason and the evidence it used.
A verdict without evidence is refused: "no reason" is not a decision.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

VERDICTS = ("accept", "reject", "defer")


@dataclass(frozen=True)
class Verdict:
    verdict: str
    reason: str
    evidence: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.verdict not in VERDICTS:
            raise ValueError("unknown verdict: %s" % self.verdict)
        if not self.reason.strip():
            raise ValueError("a verdict needs a reason")
        if not self.evidence:
            raise ValueError("a verdict needs evidence")

    def as_dict(self) -> Dict[str, Any]:
        return {"verdict": self.verdict, "reason": self.reason,
                "evidence": list(self.evidence)}
