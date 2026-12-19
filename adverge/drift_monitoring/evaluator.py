"""Drift evaluation (Part 325).

Evaluates a detector report against policy and names the action: none, watch, or
retune. The mapping is explicit.
"""
from __future__ import annotations

from typing import Any, Dict


def evaluate(report: Dict[str, Any], *, watch_at: float = 0.05,
             retune_at: float = 0.15) -> Dict[str, Any]:
    if watch_at > retune_at:
        raise ValueError("watch_at must be <= retune_at")
    state = report.get("state")
    if state == "insufficient":
        return {"action": "watch", "reason": "not enough samples"}
    if state == "stable":
        return {"action": "none", "reason": "within tolerance"}
    ratio = float(report.get("ratio", 0.0))
    action = "retune" if ratio >= retune_at else "watch"
    return {"action": action, "ratio": ratio,
            "reason": "drift above %s" % ("retune" if action == "retune" else "watch")}
