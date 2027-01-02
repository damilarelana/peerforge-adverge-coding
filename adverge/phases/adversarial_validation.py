"""Adversarial validation (Part 30, Part 26).

Tries to refute a claim with counter-evidence before accepting it. Refutation
wins ties: if any high-quality counter-observation exists, the verdict is
refuted, and the report names the observation.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping


def validate(claim: str, support: Iterable[Mapping[str, Any]] = (),
             refute: Iterable[Mapping[str, Any]] = ()) -> Dict[str, Any]:
    if not str(claim).strip():
        raise ValueError("claim is required")
    supports = [dict(row) for row in support]
    refutes = [dict(row) for row in refute]
    serious = [row for row in refutes if str(row.get("strength", "weak")) == "strong"]
    if serious:
        return {"claim": claim, "verdict": "refuted",
                "reason": "strong counter-evidence: %s" % serious[0].get("detail", ""),
                "support": len(supports), "refute": len(refutes)}
    if refutes:
        return {"claim": claim, "verdict": "inconclusive",
                "reason": "counter-evidence is weak", "support": len(supports),
                "refute": len(refutes)}
    if supports:
        return {"claim": claim, "verdict": "supported",
                "reason": "%d supporting observation(s)" % len(supports),
                "support": len(supports), "refute": 0}
    return {"claim": claim, "verdict": "inconclusive",
            "reason": "no evidence either way", "support": 0, "refute": 0}
