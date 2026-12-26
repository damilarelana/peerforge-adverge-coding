"""Multi-witness agreement (Part 22).

A formalization is accepted only when at least N independent witnesses agree and
none disagree. A disagreeing witness blocks.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def judge(witnesses: Iterable[Mapping[str, Any]], *, minimum: int = 2) -> Dict[str, Any]:
    if minimum < 1:
        raise ValueError("minimum must be >= 1")
    rows = [dict(row) for row in witnesses]
    agree = [row.get("id") for row in rows if row.get("agrees")]
    disagree = [row.get("id") for row in rows if not row.get("agrees")]
    return {"witnesses": len(rows), "agree": agree, "disagree": disagree,
            "accepted": not disagree and len(agree) >= minimum}
