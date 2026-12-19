"""Pattern schema (Part 49).

A pattern record has an id, a kind, a body, and at least one source. Validation
is explicit so a malformed pattern is refused at the boundary.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

KINDS = ("strategy", "failure", "tool", "layout", "heuristic")


@dataclass
class Pattern:
    id: str
    kind: str
    body: str
    sources: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.body.strip():
            raise ValueError("id and body are required")
        if self.kind not in KINDS:
            raise ValueError("unknown kind: %s" % self.kind)
        if not self.sources:
            raise ValueError("a pattern needs at least one source")

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "kind": self.kind, "body": self.body,
                "sources": list(self.sources), "tags": list(self.tags)}
