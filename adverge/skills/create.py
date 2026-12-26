"""Skill creation (Part 45).

Creates a skill record with a name, tags, and a success criterion. A skill
without a criterion cannot be evaluated and is refused.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class Skill:
    name: str
    tags: List[str] = field(default_factory=list)
    criterion: str = ""

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("skill name is required")
        if not self.criterion.strip():
            raise ValueError("a skill needs a success criterion")

    def as_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "tags": list(self.tags),
                "criterion": self.criterion}
