"""Harness evolution (Part 45).

Promotes a harness change only when the observed delta clears the margin on
enough samples. A regression is refused and named.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Sequence


def evaluate(before: Iterable[float], after: Iterable[float], *,
             margin: float = 0.05, minimum: int = 3) -> Dict[str, Any]:
    base, improved = list(before), list(after)
    if len(base) < minimum or len(improved) < minimum:
        return {"promote": False, "reason": "insufficient samples"}
    delta = sum(improved) / len(improved) - sum(base) / len(base)
    if delta < 0:
        return {"promote": False, "reason": "regression", "delta": round(delta, 6)}
    if delta < margin:
        return {"promote": False, "reason": "below margin", "delta": round(delta, 6)}
    return {"promote": True, "reason": "", "delta": round(delta, 6)}
