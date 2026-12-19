"""Evaluation discipline (Part 35, Part 38).

Refuses to compare two runs unless they used the same protocol: model, seed set,
sample size, and metric definition. A comparison across different protocols is
reported as invalid, not as a result.
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping

PROTOCOL_FIELDS = ("metric", "n", "seeds", "model", "dataset")


def comparable(left: Mapping[str, Any], right: Mapping[str, Any]) -> Dict[str, Any]:
    differences: List[Dict[str, Any]] = []
    for field in PROTOCOL_FIELDS:
        if left.get(field) != right.get(field):
            differences.append({"field": field, "left": left.get(field),
                                "right": right.get(field)})
    return {"comparable": not differences, "differences": differences}


def compare(left: Mapping[str, Any], right: Mapping[str, Any]) -> Dict[str, Any]:
    check = comparable(left, right)
    if not check["comparable"]:
        return {"valid": False, "reason": "different evaluation protocols",
                "differences": check["differences"]}
    return {"valid": True, "delta": round(float(right.get("score", 0))
                                          - float(left.get("score", 0)), 6)}
