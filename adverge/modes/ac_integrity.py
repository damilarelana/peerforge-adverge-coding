"""AC round integrity (Part 9.2).

A round is complete only when it has drafts, at least min_critics critiques, and
a verification record. Missing pieces are named.
"""
from __future__ import annotations

from typing import Any, Dict


def check(round_row: Dict[str, Any], *, min_critics: int = 2) -> Dict[str, Any]:
    problems = []
    if not round_row.get("drafts"):
        problems.append("no drafts")
    if len(round_row.get("critics", [])) < min_critics:
        problems.append("fewer than %d critics" % min_critics)
    if not round_row.get("verification"):
        problems.append("no verification")
    return {"round": round_row.get("round"), "problems": problems,
            "ok": not problems}
