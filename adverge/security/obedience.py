"""Obedience check (Part 283).

Compares the steps an agent was instructed to follow with the steps it actually
ran. A missing or extra step is a deviation; silence is not compliance.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


def compare(instructed: Iterable[str], executed: Iterable[str]) -> Dict[str, Any]:
    expected = [str(step) for step in instructed]
    actual = [str(step) for step in executed]
    missing = [step for step in expected if step not in actual]
    extra = [step for step in actual if step not in expected]
    order_ok = [step for step in actual if step in expected] == \
        [step for step in expected if step in actual]
    return {"instructed": len(expected), "executed": len(actual),
            "missing": missing, "extra": extra, "order_preserved": order_ok,
            "compliant": not missing and not extra and order_ok}
