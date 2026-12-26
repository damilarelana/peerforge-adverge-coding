"""Run provenance (Part 122).

Records what produced a run: commit, config hash, and seed. A missing field is
refused so a result cannot be unattributable.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass(frozen=True)
class RunProvenance:
    commit: str
    config_hash: str
    seed: int

    def __post_init__(self) -> None:
        if not self.commit.strip() or not self.config_hash.strip():
            raise ValueError("commit and config_hash are required")

    def as_dict(self) -> Dict[str, Any]:
        return {"commit": self.commit, "config_hash": self.config_hash,
                "seed": self.seed}
