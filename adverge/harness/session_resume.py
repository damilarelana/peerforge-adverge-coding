"""Session resume (Part 137).

Builds a resume point from a checkpoint record. A checkpoint missing a run id or
stage is refused; resuming is never guessed.
"""
from __future__ import annotations

from typing import Any, Dict, Mapping


def plan(checkpoint: Mapping[str, Any]) -> Dict[str, Any]:
    missing = [field for field in ("run_id", "stage") if not str(checkpoint.get(field, "")).strip()]
    if missing:
        return {"ok": False, "missing": missing}
    return {"ok": True, "run_id": checkpoint["run_id"],
            "stage": int(checkpoint["stage"]),
            "round": int(checkpoint.get("round", 0)),
            "resume_from": "stage %s" % checkpoint["stage"]}
