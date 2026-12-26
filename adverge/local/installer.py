"""Local installer plan (Part 215).

Produces the steps to install a local model and refuses a plan that would write
outside the declared root. The plan is data; nothing is executed here.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict


def plan(root: Path | str, *, model: str, destination: str) -> Dict[str, Any]:
    if not model.strip():
        raise ValueError("model is required")
    base = Path(root).resolve()
    target = (base / destination).resolve()
    if base not in target.parents and target != base:
        return {"ok": False, "reason": "destination escapes the install root",
                "steps": []}
    return {"ok": True, "steps": ["download %s" % model,
                                  "verify checksum",
                                  "link into %s" % target],
            "destination": str(target), "model": model}
