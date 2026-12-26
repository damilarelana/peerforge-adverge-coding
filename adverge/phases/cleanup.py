"""CLEANUP phase (Part 5.C interface, now implemented).

Removes per-round agent workspaces after their results are recorded. It is
idempotent and never raises for a missing directory. A failed cleanup is
reported, not swallowed.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List

from adverge.phases.workspace import clear_round


def cleanup_rounds(task_id: str, stage: int, rounds: List[int], *,
                   base: Path | None = None) -> Dict[str, object]:
    removed = []
    errors = []
    for round_num in rounds:
        try:
            clear_round(task_id, stage, round_num, base=base)
            removed.append(round_num)
        except OSError as exc:
            errors.append({"round": round_num, "error": str(exc)})
    return {"removed": removed, "errors": errors}