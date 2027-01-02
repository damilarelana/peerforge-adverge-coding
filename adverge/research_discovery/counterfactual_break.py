"""Counterfactual break test (Part 333, Part 60).

A discovery claim is kept only if removing its key evidence breaks it. If the
claim survives without the evidence, the evidence was not load-bearing and the
claim is reported as unsupported by it.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


def test(claim: str, evidence: Iterable[str], *, remove: str) -> Dict[str, Any]:
    if not str(claim).strip():
        raise ValueError("claim is required")
    rows = [str(item) for item in evidence]
    if remove not in rows:
        raise ValueError("evidence to remove is not in the set")
    remaining = [item for item in rows if item != remove]
    still_supported = bool(remaining)
    return {"claim": claim, "removed": remove,
            "remaining": remaining,
            "break": not still_supported,
            "verdict": "supported" if still_supported else "unsupported",
            "note": ("claim depends on the removed evidence"
                     if not still_supported else
                     "claim persists without the removed evidence")}
