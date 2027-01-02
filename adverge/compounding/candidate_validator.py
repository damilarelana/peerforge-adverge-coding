"""Candidate validation (Part 39).

A candidate needs evidence and a passing gate. Both are checked; the missing one
is named.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def validate(candidate: Dict[str, Any], *, gate: Dict[str, Any]) -> Dict[str, Any]:
    problems = []
    if not candidate.get("id"):
        problems.append("missing id")
    if not list(candidate.get("evidence", [])):
        problems.append("no evidence")
    if not gate.get("ok"):
        problems.append("gate: %s" % gate.get("reason", "failed"))
    return {"ok": not problems, "problems": problems}
