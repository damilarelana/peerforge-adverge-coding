"""Local verdict combination (Part 34).

Any fail rejects, any defer defers, all pass accepts. Empty input defers.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def combine(verdicts: Iterable[str]) -> Dict[str, Any]:
    rows = [str(value) for value in verdicts]
    if not rows:
        return {"verdict": "defer", "reason": "no verdicts"}
    if "reject" in rows:
        return {"verdict": "reject", "reason": "a check rejected"}
    if "defer" in rows:
        return {"verdict": "defer", "reason": "a check deferred"}
    if all(row == "accept" for row in rows):
        return {"verdict": "accept", "reason": "all checks accepted"}
    return {"verdict": "defer", "reason": "unrecognised verdict present"}
