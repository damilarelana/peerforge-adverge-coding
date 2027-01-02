"""Change decision records (Part 22, Part 33).

Every notable change carries a record: what changed, why, what evidence supports
it, and what would make it wrong. A record missing any of those is refused, so a
change cannot be "documented" by a title alone.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class Decision:
    id: str
    change: str
    reason: str
    evidence: List[str] = field(default_factory=list)
    falsifier: str = ""
    alternatives: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        for name in ("id", "change", "reason", "falsifier"):
            if not str(getattr(self, name)).strip():
                raise ValueError("%s is required" % name)
        if not self.evidence:
            raise ValueError("a decision needs at least one evidence item")

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "change": self.change, "reason": self.reason,
                "evidence": list(self.evidence), "falsifier": self.falsifier,
                "alternatives": list(self.alternatives)}


def validate(records: List[Decision]) -> Dict[str, Any]:
    ids = [record.id for record in records]
    duplicates = sorted({ident for ident in ids if ids.count(ident) > 1})
    return {"records": len(records), "duplicates": duplicates,
            "ok": bool(records) and not duplicates,
            "records_with_evidence": sum(1 for record in records if record.evidence)}
