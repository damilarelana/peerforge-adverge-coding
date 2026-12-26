"""VTP schema (Part 325).

A verification-task protocol record: id, scenario, expectations, and evidence.
A record without expectations cannot be checked and is refused.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class Protocol:
    id: str
    scenario: str
    expectations: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.scenario.strip():
            raise ValueError("id and scenario are required")
        if not self.expectations:
            raise ValueError("a protocol needs at least one expectation")

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "scenario": self.scenario,
                "expectations": list(self.expectations),
                "evidence": list(self.evidence)}
