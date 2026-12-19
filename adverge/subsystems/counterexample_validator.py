"""Counterexample validation (Part 57).

A counterexample proves a draft wrong only when the call actually fails in the
declared way. The validator checks the case shape, runs the supplied callable,
and reports a typed outcome; it never assumes a case failed because it was
supposed to.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterable, List, Mapping

OUTCOMES = ("FAILED_AS_EXPECTED", "PASSED_UNEXPECTEDLY", "INVALID_CASE")


@dataclass
class CaseResult:
    case: Dict[str, Any]
    outcome: str
    detail: str = ""

    @property
    def proved_failure(self) -> bool:
        return self.outcome == "FAILED_AS_EXPECTED"

    def as_dict(self) -> Dict[str, Any]:
        return {"case": self.case, "outcome": self.outcome,
                "detail": self.detail}


def validate_case(case: Mapping[str, Any]) -> List[str]:
    problems = []
    args = case.get("args")
    if not isinstance(args, dict):
        problems.append("args must be a mapping")
    else:
        for name, value in args.items():
            if not isinstance(name, str) or not name.isidentifier():
                problems.append("invalid parameter name: %r" % (name,))
            try:
                json_value = __import__("json").dumps(value)
            except (TypeError, ValueError):
                problems.append("unserialisable value for %s" % name)
                continue
            if len(json_value) > 100_000:
                problems.append("value too large for %s" % name)
    if not case.get("reason"):
        problems.append("case has no reason")
    return problems


def run_case(case: Mapping[str, Any], call: Callable[..., Any]) -> CaseResult:
    problems = validate_case(case)
    if problems:
        return CaseResult(dict(case), "INVALID_CASE", "; ".join(problems))
    try:
        call(**copy.deepcopy(dict(case["args"])))
    except Exception as exc:
        return CaseResult(dict(case), "FAILED_AS_EXPECTED",
                          "%s: %s" % (type(exc).__name__, exc))
    return CaseResult(dict(case), "PASSED_UNEXPECTEDLY",
                      "call accepted the boundary input")


def evaluate(results: Iterable[CaseResult]) -> Dict[str, Any]:
    rows = list(results)
    proved = [row for row in rows if row.proved_failure]
    invalid = [row for row in rows if row.outcome == "INVALID_CASE"]
    unexpected = [row for row in rows if row.outcome == "PASSED_UNEXPECTEDLY"]
    return {"total": len(rows), "proved": len(proved),
            "unexpected": len(unexpected), "invalid": len(invalid),
            "ok": bool(rows) and not unexpected and not invalid,
            "results": [row.as_dict() for row in rows]}