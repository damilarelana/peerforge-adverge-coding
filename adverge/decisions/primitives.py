"""Typed decisions (Part 252).

A decision is one of ALLOW, DENY, ABSTAIN with a confidence and a provenance.
ABSTAIN is a first-class outcome: it means the system knows it does not know,
and the caller must treat it as "not allowed" for anything safety-bearing.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Mapping

PROVENANCE = ("MEASURED", "DERIVED", "SYNTHETIC")


class DecisionKind(str, Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    ABSTAIN = "ABSTAIN"


@dataclass(frozen=True)
class Verdict:
    kind: DecisionKind
    confidence: float
    reason: str
    provenance: str = "DERIVED"

    def __post_init__(self) -> None:
        if self.provenance not in PROVENANCE:
            raise ValueError("unknown provenance: %r" % (self.provenance,))
        if not 0.0 <= float(self.confidence) <= 1.0:
            raise ValueError("confidence must be in [0, 1]")

    @property
    def allowed(self) -> bool:
        return self.kind is DecisionKind.ALLOW

    def as_dict(self) -> Dict[str, Any]:
        return {"kind": self.kind.value, "confidence": self.confidence,
                "reason": self.reason, "provenance": self.provenance}


def classify(confidence: float, *, allow_at: float = 0.8,
             deny_at: float = 0.3, reason: str = "") -> Verdict:
    """Map a calibrated confidence to a verdict; the middle band abstains."""
    value = float(confidence)
    if value >= allow_at:
        return Verdict(DecisionKind.ALLOW, value, reason or "confidence above allow threshold")
    if value <= deny_at:
        return Verdict(DecisionKind.DENY, value, reason or "confidence below deny threshold")
    return Verdict(DecisionKind.ABSTAIN, value, reason or "confidence in abstention band")


def from_row(row: Mapping[str, Any]) -> Verdict:
    """Rebuild a verdict from persisted data; unknown kinds fail closed."""
    try:
        kind = DecisionKind(str(row.get("kind", "")).upper())
    except ValueError as exc:
        raise ValueError("unknown decision kind: %r" % (row.get("kind"),)) from exc
    return Verdict(kind, float(row.get("confidence", 0.0)),
                   str(row.get("reason", "")),
                   str(row.get("provenance", "DERIVED")))