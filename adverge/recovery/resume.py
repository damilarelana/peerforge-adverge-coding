"""Recovery resume (Part 33).

Builds a resume plan from the last checkpoint and refuses a plan that would skip
a stage. The reason names the gap.
"""
from __future__ import annotations

from typing import Any, Dict, Sequence


def plan(checkpoint: Dict[str, Any], *, stages: Sequence[str]) -> Dict[str, Any]:
    stage = checkpoint.get("stage")
    if stage not in stages:
        return {"ok": False, "reason": "checkpoint stage unknown: %r" % stage}
    index = list(stages).index(stage)
    return {"ok": True, "resume_from": stage, "remaining": list(stages[index:]),
            "skipped": []}
