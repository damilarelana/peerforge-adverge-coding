"""Convergence decision (Part 9.2).

Converges when there are no new high objections and the score delta is within
epsilon. A shrinking delta alone is not convergence.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def decide(history: Iterable[Dict[str, Any]], *, epsilon: float = 0.01) -> Dict[str, Any]:
    rows = list(history)
    if len(rows) < 2:
        return {"converged": False, "reason": "need at least two rounds"}
    last, previous = rows[-1], rows[-2]
    new_high = [row for row in last.get("objections", [])
                if str(row.get("severity")) == "high"
                and row not in previous.get("objections", [])]
    delta = abs(float(last.get("score", 0.0)) - float(previous.get("score", 0.0)))
    converged = not new_high and delta <= epsilon
    return {"converged": converged, "delta": round(delta, 6),
            "new_high": len(new_high),
            "reason": "" if converged else "new high objections or delta above epsilon"}
