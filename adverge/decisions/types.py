"""Decision types (Part 34).

The shared question/answer shapes crossing a backend boundary.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass(frozen=True)
class Question:
    id: str
    prompt: str
    facts: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.prompt.strip():
            raise ValueError("id and prompt are required")


@dataclass(frozen=True)
class Answer:
    verdict: str
    reason: str
    evidence: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.verdict not in ("accept", "reject", "defer"):
            raise ValueError("unknown verdict: %s" % self.verdict)
        if not self.reason.strip():
            raise ValueError("an answer needs a reason")
