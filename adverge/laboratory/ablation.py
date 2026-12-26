"""Ablation runs (Part 35).

Compares a full run with an ablated run and reports the delta. A missing arm is
reported as incomplete; no delta is invented.
"""
from __future__ import annotations

from typing import Any, Dict


def compare(full: Dict[str, Any], ablated: Dict[str, Any]) -> Dict[str, Any]:
    if "score" not in full or "score" not in ablated:
        return {"complete": False, "reason": "an arm has no score"}
    delta = round(float(full["score"]) - float(ablated["score"]), 6)
    return {"complete": True, "delta": delta,
            "contributes": delta > 0, "full": full["score"],
            "ablated": ablated["score"]}
