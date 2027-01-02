"""Skill evaluation (Part 45).

Scores a skill by success rate on enough samples and names its state. Too few
samples is `unproven`, never assumed good.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def evaluate(outcomes: Iterable[bool], *, minimum: int = 3,
             pass_at: float = 0.7) -> Dict[str, Any]:
    rows = [bool(value) for value in outcomes]
    if len(rows) < minimum:
        return {"samples": len(rows), "state": "unproven", "rate": None}
    rate = sum(1 for row in rows if row) / len(rows)
    return {"samples": len(rows), "rate": round(rate, 4),
            "state": "effective" if rate >= pass_at else "ineffective"}
