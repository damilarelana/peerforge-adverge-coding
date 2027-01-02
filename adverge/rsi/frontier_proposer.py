"""Frontier proposals (Part 141).

Proposes the next improvement from the current frontier: the highest-value gap
that is not blocked. No gap returns `None` with a reason.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def propose(gaps: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    rows = [dict(gap) for gap in gaps if not gap.get("blocked", False)]
    if not rows:
        return {"chosen": None, "reason": "no unblocked gap"}
    rows.sort(key=lambda gap: (-float(gap.get("value", 0.0)), str(gap.get("id"))))
    return {"chosen": rows[0].get("id"), "value": rows[0].get("value"),
            "candidates": len(rows)}
