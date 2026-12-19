"""Critique validation (Part 10, Part 26).

An objection must name a lens, a problem, and evidence. A critique that fails
validation is not "no objections" — it is a protocol error, and the caller must
treat it as such rather than reading an empty list as approval.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping

REQUIRED = ("lens", "problem")
OPTIONAL = ("severity", "evidence", "proposed_fix", "target_agent", "ids")
SEVERITIES = ("low", "medium", "high", "critical")


@dataclass(frozen=True)
class Problem:
    index: int
    field: str
    message: str

    def as_dict(self) -> Dict[str, Any]:
        return {"index": self.index, "field": self.field, "message": self.message}


def validate(objections: Iterable[Mapping[str, Any]], *,
             require_evidence: bool = False) -> Dict[str, Any]:
    rows = list(objections)
    problems: List[Problem] = []
    if not isinstance(objections, (list, tuple)):
        return {"ok": False, "count": 0,
                "problems": [{"index": -1, "field": "objections",
                              "message": "must be a list"}]}
    for index, row in enumerate(rows):
        if not isinstance(row, Mapping):
            problems.append(Problem(index, "objection", "must be an object"))
            continue
        for field in REQUIRED:
            if not str(row.get(field, "")).strip():
                problems.append(Problem(index, field, "is required"))
        if require_evidence and not str(row.get("evidence", "")).strip():
            problems.append(Problem(index, "evidence", "is required"))
        severity = str(row.get("severity", "medium"))
        if severity not in SEVERITIES:
            problems.append(Problem(index, "severity",
                                    "must be one of %s" % ", ".join(SEVERITIES)))
        unknown = sorted(set(row) - set(REQUIRED) - set(OPTIONAL))
        if unknown:
            problems.append(Problem(index, "unknown",
                                    "unknown fields: %s" % ", ".join(unknown)))
    return {"ok": not problems, "count": len(rows),
            "problems": [problem.as_dict() for problem in problems]}


def require_valid(objections: Iterable[Mapping[str, Any]], **kwargs: Any) -> List[Dict[str, Any]]:
    rows = [dict(row) for row in objections]
    report = validate(rows, **kwargs)
    if not report["ok"]:
        raise ValueError("invalid critique: %s" % report["problems"][:3])
    return rows


def empty_critique_is_not_approval(objections: Iterable[Mapping[str, Any]]) -> bool:
    """True only when a critique passed validation *and* had no objections."""
    rows = list(objections)
    return validate(rows)["ok"] and not rows
