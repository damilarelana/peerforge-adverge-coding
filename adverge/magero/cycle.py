"""Magero cycle (Part 138).

One improve-measure-check cycle with explicit phases. A cycle that fails its check
does not report completion.
"""
from __future__ import annotations

from typing import Any, Callable, Dict


def run(*, improve: Callable[[], Any], measure: Callable[[], float],
        check: Callable[[float], bool]) -> Dict[str, Any]:
    improve()
    score = round(float(measure()), 6)
    passed = bool(check(score))
    return {"score": score, "passed": passed,
            "phases": ["improve", "measure", "check"],
            "complete": passed}
