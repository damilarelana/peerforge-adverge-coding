"""Constraint preservation across compaction (Part 12.41, CONST-1..3).

Constraints are state with an owner, a scope, and an expiry. Compaction may
summarise prose, but it may not lose a constraint: every surviving constraint
must be referenced by id in the summary (CONST-2 pointers, not replacements).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional

from adverge import timeutil

SEVERITIES = ("low", "medium", "high")


@dataclass
class Constraint:
    id: str
    statement: str
    scope: str = "run"
    owner: str = ""
    expires_at: Optional[str] = None
    severity: str = "high"
    check: str = ""

    def __post_init__(self) -> None:
        if not re.match(r"^[A-Z][A-Z0-9_-]*$", self.id):
            raise ValueError("constraint id must be an uppercase token: %r" % self.id)
        if not self.statement.strip():
            raise ValueError("constraint %s has no statement" % self.id)
        if self.severity not in SEVERITIES:
            raise ValueError("unknown severity: %s" % self.severity)

    def active(self, *, now: Optional[str] = None) -> bool:
        if not self.expires_at:
            return True
        return (now or timeutil.iso()) < self.expires_at

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "statement": self.statement, "scope": self.scope,
                "owner": self.owner, "expires_at": self.expires_at,
                "severity": self.severity, "check": self.check}


@dataclass
class ConstraintSet:
    constraints: List[Constraint] = field(default_factory=list)

    def add(self, constraint: Constraint) -> None:
        if any(existing.id == constraint.id for existing in self.constraints):
            raise ValueError("duplicate constraint id: %s" % constraint.id)
        self.constraints.append(constraint)

    def active(self, *, now: Optional[str] = None) -> List[Constraint]:
        return [constraint for constraint in self.constraints
                if constraint.active(now=now)]

    def ids(self) -> List[str]:
        return [constraint.id for constraint in self.constraints]

    def expired(self, *, now: Optional[str] = None) -> List[Constraint]:
        return [constraint for constraint in self.constraints
                if not constraint.active(now=now)]

    def verify(self) -> Dict[str, Any]:
        """A constraint with a check must name a check id; report violations."""
        missing = [constraint.id for constraint in self.constraints
                   if constraint.severity == "high" and not constraint.check]
        return {"total": len(self.constraints), "missing_check": missing,
                "ok": not missing}


def check_preserved(constraints: Iterable[Constraint], summary: str) -> Dict[str, Any]:
    """CONST-2: every constraint id must appear in the summary text."""
    rows = list(constraints)
    text = summary or ""
    lost = [constraint.id for constraint in rows if constraint.id not in text]
    return {"total": len(rows), "preserved": len(rows) - len(lost),
            "lost": lost, "ok": not lost}


def require_preserved(constraints: Iterable[Constraint], summary: str) -> str:
    """Return the summary or raise; a compaction that loses a constraint is invalid."""
    report = check_preserved(constraints, summary)
    if not report["ok"]:
        raise ValueError("compaction lost constraint(s): %s"
                         % ", ".join(report["lost"]))
    return summary