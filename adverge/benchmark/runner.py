"""Benchmark runner (Part 35, Part 52).

A case is a task plus an expectation. The runner never scores itself: it calls
the supplied ``invoke`` and compares the returned status and thresholds. An
exception is a failed case, not a skipped one.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterable, List


@dataclass(frozen=True)
class Case:
    name: str
    task: str
    mode: str = "swarm_convergence"
    expect_status: str = "completed"
    min_coverage: float = 0.0
    tags: tuple[str, ...] = field(default_factory=tuple)


def run_case(case: Case, invoke: Callable[[Case], Dict[str, Any]]) -> Dict[str, Any]:
    try:
        result = invoke(case) or {}
    except Exception as exc:
        return {"case": case.name, "passed": False,
                "error": "%s: %s" % (type(exc).__name__, exc), "result": None}
    status = str(result.get("status", ""))
    coverage = float(result.get("coverage_line", 0.0))
    reasons = []
    if status != case.expect_status:
        reasons.append("status %r != %r" % (status, case.expect_status))
    if coverage < case.min_coverage:
        reasons.append("coverage %.3f < %.2f" % (coverage, case.min_coverage))
    return {"case": case.name, "passed": not reasons, "reasons": reasons,
            "status": status, "coverage_line": coverage, "result": result}


def run_suite(cases: Iterable[Case], invoke: Callable[[Case], Dict[str, Any]],
              *, min_pass_rate: float = 0.8) -> Dict[str, Any]:
    rows = [run_case(case, invoke) for case in cases]
    total = len(rows)
    passed = sum(1 for row in rows if row["passed"])
    rate = round(passed / total, 4) if total else 0.0
    return {"total": total, "passed": passed,
            "failed": [row for row in rows if not row["passed"]],
            "pass_rate": rate,
            "ok": total > 0 and rate >= min_pass_rate,
            "results": rows}


def cases_from_rows(rows: Iterable[Dict[str, Any]]) -> List[Case]:
    cases = []
    for row in rows:
        cases.append(Case(name=str(row["name"]), task=str(row["task"]),
                          mode=str(row.get("mode", "swarm_convergence")),
                          expect_status=str(row.get("expect_status", "completed")),
                          min_coverage=float(row.get("min_coverage", 0.0)),
                          tags=tuple(row.get("tags", []))))
    return cases