"""Checkpoint records (Part 72).

A checkpoint is an immutable snapshot descriptor: run id, stage, round, and the
hashes needed to resume. Loading a missing checkpoint raises; it is never treated
as "start over" silently.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class Checkpoint:
    run_id: str
    stage: int
    round: int
    hashes: Dict[str, str] = field(default_factory=dict)
    ts: str = ""

    def __post_init__(self) -> None:
        if not self.run_id.strip():
            raise ValueError("run_id is required")
        if self.stage < 0 or self.round < 0:
            raise ValueError("stage and round must be non-negative")

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)


def save(directory: Path | str, checkpoint: Checkpoint) -> Path:
    folder = Path(directory)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / ("%s-s%d-r%d.json" % (checkpoint.run_id, checkpoint.stage,
                                            checkpoint.round))
    target.write_text(json.dumps(checkpoint.as_dict(), indent=2, sort_keys=True),
                      encoding="utf-8")
    return target


def load(directory: Path | str, run_id: str) -> Checkpoint:
    folder = Path(directory)
    matches = sorted(folder.glob("%s-s*-r*.json" % run_id))
    if not matches:
        raise FileNotFoundError("no checkpoint for run %s" % run_id)
    payload = json.loads(matches[-1].read_text(encoding="utf-8"))
    return Checkpoint(**payload)
