"""Test grader (Part 296): turn verification metrics into a typed verdict.

The grader is a pure mapping over evidence. Missing evidence abstains; it never
fills a hole with a pass.
"""
from __future__ import annotations

from typing import Any, Mapping, Optional

from adverge.decisions.primitives import DecisionKind, Verdict


def grade_metrics(metrics: Mapping[str, Any], *,
                  line_min: float = 0.80, branch_min: float = 0.70,
                  require_canary: bool = True) -> Verdict:
    required = ("pytest", "coverage_line", "coverage_branch")
    if any(key not in metrics for key in required):
        return Verdict(DecisionKind.ABSTAIN, 0.4,
                       "incomplete verification evidence",
                       "MEASURED")
    failures = []
    if metrics["pytest"] != 0:
        failures.append("pytest exit %s" % metrics["pytest"])
    if float(metrics["coverage_line"]) < line_min:
        failures.append("line coverage %.3f < %.2f"
                        % (float(metrics["coverage_line"]), line_min))
    if float(metrics["coverage_branch"]) < branch_min:
        failures.append("branch coverage %.3f < %.2f"
                        % (float(metrics["coverage_branch"]), branch_min))
    if require_canary and metrics.get("canary_all_failed") is not True:
        failures.append("canary did not fail as required")
    for key in ("mypy_exit", "ruff_exit"):
        if key in metrics and metrics[key] != 0:
            failures.append("%s exit %s" % (key, metrics[key]))
    if failures:
        confidence = max(0.05, 1.0 - len(failures) / 8.0)
        return Verdict(DecisionKind.DENY, round(confidence, 3),
                       "; ".join(failures), "MEASURED")
    return Verdict(DecisionKind.ALLOW, 1.0, "all verification gates pass",
                   "MEASURED")


def grade_verification_file(path) -> Optional[Verdict]:
    import json
    from pathlib import Path

    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return grade_metrics(payload)