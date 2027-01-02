"""Risk-ordered patches (Part 38).

Orders patches so the riskiest is reviewed first. A patch without a declared risk
is placed last and reported, never assumed low.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List

RANK = {"high": 0, "medium": 1, "low": 2}


def order(patches: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    rows = [dict(patch) for patch in patches]
    unknown = [row.get("id") for row in rows if row.get("risk") not in RANK]
    ordered = sorted(rows, key=lambda row: (RANK.get(str(row.get("risk")), 9),
                                            str(row.get("id"))))
    return {"ordered": ordered, "unknown_risk": unknown,
            "first": ordered[0].get("id") if ordered else None}
