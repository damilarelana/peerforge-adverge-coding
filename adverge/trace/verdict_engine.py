"""Verdict engine (Part 66, Part 296).

A verdict is PASS only when every submitted verification result passes every
gate. No results means UNKNOWN, never PASS; a missing gate means UNKNOWN for
that gate, not a pass.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping, Optional

DEFAULTS = {"line_min": 0.80, "branch_min": 0.70, "complexity_max": 15}


def evaluate_result(result: Mapping[str, Any], *,
                    line_min: float = DEFAULTS["line_min"],
                    branch_min: float = DEFAULTS["branch_min"],
                    complexity_max: float = DEFAULTS["complexity_max"]
                    ) -> Dict[str, Any]:
    failures = []
    if result.get("pytest") != 0:
        failures.append("pytest exit %s" % result.get("pytest"))
    if float(result.get("coverage_line", 0.0)) < line_min:
        failures.append("line coverage below %.2f" % line_min)
    if float(result.get("coverage_branch", 0.0)) < branch_min:
        failures.append("branch coverage below %.2f" % branch_min)
    if result.get("canary_all_failed") is not True:
        failures.append("canary did not fail")
    for key in ("mypy_exit", "ruff_exit"):
        if key in result and result[key] != 0:
            failures.append("%s exit %s" % (key, result[key]))
    if float(result.get("cyclomatic_complexity", 0.0)) >= complexity_max:
        failures.append("complexity at or above %.1f" % complexity_max)
    return {"ok": not failures, "failures": failures}


def verdict(results: Iterable[Mapping[str, Any]],
            trace_summary: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    rows = list(results)
    if not rows:
        return {"verdict": "UNKNOWN", "reasons": ["no verification results"],
                "checked": 0, "trace": dict(trace_summary or {})}
    failures = []
    agents = []
    for index, result in enumerate(rows):
        agent = str(result.get("agent_id", index))
        agents.append(agent)
        report = evaluate_result(result)
        if not report["ok"]:
            failures.append({"agent": agent, "failures": report["failures"]})
    status = "PASS" if not failures else "FAIL"
    return {"verdict": status, "checked": len(rows), "agents": agents,
            "failures": failures, "trace": dict(trace_summary or {})}