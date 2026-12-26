"""Counterfactual break (Part 333).

A claim is load-bearing only if removing its evidence changes the verdict.
Removing evidence that leaves the verdict unchanged is reported as redundant.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def test(claim: str, evidence: Iterable[str], *, remove: str,
         verdict_before: str = "supported") -> Dict[str, Any]:
    rows = [str(item) for item in evidence]
    if remove not in rows:
        raise ValueError("evidence not present: %s" % remove)
    remaining = [item for item in rows if item != remove]
    verdict_after = "supported" if remaining else "inconclusive"
    return {"claim": claim, "removed": remove, "status": "supported",
            "verdict_after": verdict_after,
            "load_bearing": verdict_after != verdict_before,
            "redundant": verdict_after == verdict_before}
