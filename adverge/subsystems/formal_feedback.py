"""Formal feedback records (Part 30, Part 31).

A verdict is only as strong as its evidence. The record refuses a pass or fail
with no evidence, and reports `inconclusive` when the evidence is insufficient
rather than rounding it to a result.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

VERDICTS = ("pass", "fail", "inconclusive")


@dataclass
class Feedback:
    claim: str
    verdict: str
    evidence: List[str] = field(default_factory=list)
    provenance: str = "MEASURED"
    notes: str = ""

    def __post_init__(self) -> None:
        if not self.claim.strip():
            raise ValueError("claim is required")
        if self.verdict not in VERDICTS:
            raise ValueError("verdict must be one of %s" % ", ".join(VERDICTS))
        if self.verdict in ("pass", "fail") and not self.evidence:
            raise ValueError("a %s verdict needs evidence" % self.verdict)
        if self.provenance not in ("MEASURED", "DERIVED", "UNKNOWN"):
            raise ValueError("unknown provenance: %s" % self.provenance)

    def as_dict(self) -> Dict[str, Any]:
        return {"claim": self.claim, "verdict": self.verdict,
                "evidence": list(self.evidence),
                "provenance": self.provenance, "notes": self.notes}


def summarise(items: List[Feedback]) -> Dict[str, Any]:
    counts: Dict[str, int] = {verdict: 0 for verdict in VERDICTS}
    for item in items:
        counts[item.verdict] += 1
    return {"total": len(items), "counts": counts,
            "ok": bool(items) and counts["fail"] == 0
            and counts["inconclusive"] == 0}
