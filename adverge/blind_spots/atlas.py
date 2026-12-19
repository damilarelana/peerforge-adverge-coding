"""Blind-spot atlas (Part 202).

Maps known gaps by kind and severity. A gap without evidence is stored as
`unverified`, not as a finding.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class Gap:
    id: str
    kind: str
    severity: str
    evidence: str = ""

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.kind.strip():
            raise ValueError("id and kind are required")
        if self.severity not in ("low", "medium", "high"):
            raise ValueError("unknown severity: %s" % self.severity)

    @property
    def verified(self) -> bool:
        return bool(self.evidence.strip())

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "kind": self.kind, "severity": self.severity,
                "verified": self.verified}


class Atlas:
    def __init__(self) -> None:
        self._rows: Dict[str, Gap] = {}

    def add(self, gap: Gap) -> Gap:
        if gap.id in self._rows:
            raise ValueError("gap already mapped: %s" % gap.id)
        self._rows[gap.id] = gap
        return gap

    def summary(self) -> Dict[str, Any]:
        by_kind: Dict[str, int] = {}
        for gap in self._rows.values():
            by_kind[gap.kind] = by_kind.get(gap.kind, 0) + 1
        return {"gaps": len(self._rows),
                "verified": sum(1 for gap in self._rows.values() if gap.verified),
                "by_kind": dict(sorted(by_kind.items()))}
