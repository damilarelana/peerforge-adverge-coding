"""Result reconciliation (Part 251).

Compares two results for the same call and reports agreement. Disagreement is a
conflict, not a vote; a missing side is `incomplete`.
"""
from __future__ import annotations

from typing import Any, Dict


def reconcile(left: Any, right: Any) -> Dict[str, Any]:
    if left is None or right is None:
        return {"agreement": None, "state": "incomplete"}
    if left == right:
        return {"agreement": True, "state": "agree"}
    return {"agreement": False, "state": "conflict", "left": left, "right": right}
