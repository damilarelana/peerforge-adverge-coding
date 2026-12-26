"""Fork feedback (Part 325).

Records what a fork produced and whether it was kept. A kept fork must name the
evidence that justified keeping it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class Feedback:
    fork_id: str
    kept: bool
    evidence: str = ""

    def __post_init__(self) -> None:
        if not self.fork_id.strip():
            raise ValueError("fork_id is required")
        if self.kept and not self.evidence.strip():
            raise ValueError("a kept fork needs evidence")

    def as_dict(self) -> Dict[str, Any]:
        return {"fork_id": self.fork_id, "kept": self.kept,
                "evidence": self.evidence}
