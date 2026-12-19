"""Dynamic grader selection (Part 296).

Different artefacts need different judges. Selection is explicit and small:
Python source goes to the tool suite; a data artefact goes to the reference
grader; anything unknown abstains rather than borrowing a grader that does not
apply.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Mapping

from adverge.decisions.primitives import DecisionKind, Verdict

PYTHON_SUFFIXES = {".py"}
DATA_SUFFIXES = {".json", ".jsonl", ".csv", ".yaml", ".yml"}


def select(artifact: Path | str) -> Dict[str, str]:
    suffix = Path(artifact).suffix.lower()
    if suffix in PYTHON_SUFFIXES:
        return {"grader": "test_suite", "reason": "python source"}
    if suffix in DATA_SUFFIXES:
        return {"grader": "reference", "reason": "structured data"}
    return {"grader": "abstain", "reason": "no grader for suffix %r" % suffix}


def grade(artifact: Path | str, metrics: Mapping[str, Any] | None = None,
          cases: Any = None) -> Verdict:
    choice = select(artifact)
    if choice["grader"] == "test_suite":
        from adverge.verification.test_grader import grade_metrics
        if metrics is None:
            return Verdict(DecisionKind.ABSTAIN, 0.4, "no metrics supplied")
        return grade_metrics(metrics)
    if choice["grader"] == "reference":
        from adverge.verification.reference import grade as grade_cases
        if not cases:
            return Verdict(DecisionKind.ABSTAIN, 0.4, "no reference cases supplied")
        report = grade_cases(cases)
        if report["ok"]:
            return Verdict(DecisionKind.ALLOW, 1.0, "reference cases pass",
                           "MEASURED")
        return Verdict(DecisionKind.DENY, float(report["pass_rate"]),
                       "%d reference case(s) failed" % len(report["failed"]),
                       "MEASURED")
    return Verdict(DecisionKind.ABSTAIN, 0.0, choice["reason"])