"""Reference grader (Part 296, Part 231): compare outputs to declared cases.

A reference case is data: an input, an expected value, and a tolerance. The
grader reports the exact mismatch; it never normalises a failure into a pass.

COD-13 adds adjudication: a *test* can be wrong, and saying so needs a record. An
adjudication writes a verdict the next run reads and **never edits the test**
(INV-COD-20) — the artefact under judgement is not the artefact a judgement may
change, or the next run grades a different thing than the last one did.
"""
from __future__ import annotations

import json as _json
import math
import time as _time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence


@dataclass(frozen=True)
class Case:
    name: str
    expected: Any
    actual: Any
    tolerance: float = 0.0


def _numeric(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def matches(expected: Any, actual: Any, tolerance: float = 0.0) -> bool:
    if _numeric(expected) and _numeric(actual):
        if tolerance:
            return math.isclose(float(expected), float(actual),
                                rel_tol=tolerance, abs_tol=tolerance)
        return float(expected) == float(actual)
    return expected == actual


def grade(cases: Iterable[Case], *, required_pass_rate: float = 1.0) -> Dict[str, Any]:
    rows = list(cases)
    failures = []
    for case in rows:
        if not matches(case.expected, case.actual, case.tolerance):
            failures.append({"case": case.name, "expected": case.expected,
                             "actual": case.actual,
                             "tolerance": case.tolerance})
    total = len(rows)
    passed = total - len(failures)
    rate = (passed / total) if total else 0.0
    return {"total": total, "passed": passed, "failed": failures,
            "pass_rate": round(rate, 6),
            "ok": total > 0 and rate >= required_pass_rate}


#: Why a test was overturned. Closed on purpose: an open set of bases means every
#: adjudication invents its own excuse.
BASES = ("test_wrong", "test_ambiguous", "environment", "flaky")

ADJUDICATIONS = "verification/adjudications.jsonl"


def adjudicate(case_id: str, verdict: str, basis: str, checker: str = "",
               *, task_dir=None, evidence: str = "", probe=None,
               runs: int = 1, path=None) -> Dict[str, Any]:
    """Record that a test's verdict is wrong, and why (COD-13).

    `test_wrong` is the strongest claim and needs corroboration: `probe` must be a
    callable that returns True when a deliberately mutated solution is rejected by
    this test. A test that passes the mutation is not catching what it claims to,
    which is the only defensible reason to overturn it. Without agreement the
    adjudication is refused with `probe_disagrees`, not written.

    `flaky` needs `runs >= 2` (INV-COD-21): one run cannot show a test is
    intermittent, only that it failed.

    Returns the row written, or `{"refused": reason}`. Nothing raises: an audit
    that crashes is an audit nobody runs.
    """
    if str(basis) not in BASES:
        return {"refused": "invalid_basis", "basis": str(basis), "allowed": list(BASES)}
    if str(basis) == "flaky" and int(runs or 0) < 2:
        return {"refused": "insufficient_runs", "runs": int(runs or 0)}
    if str(basis) == "test_wrong":
        if not callable(probe):
            return {"refused": "probe_missing"}
        try:
            agrees = bool(probe())
        except Exception as exc:                      # noqa: BLE001
            return {"refused": "probe_error", "detail": type(exc).__name__}
        if not agrees:
            return {"refused": "probe_disagrees"}
    row = {"case_id": str(case_id), "verdict": str(verdict), "basis": str(basis),
           "checker": str(checker), "evidence": str(evidence),
           "runs": int(runs or 1), "at": _time.time(), "state": "recorded"}
    target = path or ((Path(task_dir) / ADJUDICATIONS) if task_dir else None)
    if target is None:
        return row
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(_json.dumps(row, sort_keys=True) + "\n")
    return row


def adjudication_for(case_id: str, task_dir=None, path=None) -> Dict[str, Any]:
    """The last adjudication for a case, or `{}`. Read-only; never edits a test."""
    target = path or ((Path(task_dir) / ADJUDICATIONS) if task_dir else None)
    if target is None:
        return {}
    target = Path(target)
    if not target.is_file():
        return {}
    latest: Dict[str, Any] = {}
    for line in target.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = _json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and str(row.get("case_id")) == str(case_id):
            latest = row
    return latest


def from_pairs(pairs: Sequence[Sequence[Any]]) -> List[Case]:
    cases = []
    for row in pairs:
        if len(row) not in (3, 4):
            raise ValueError("each pair must be (name, expected, actual[, tolerance])")
        cases.append(Case(row[0], row[1], row[2],
                          float(row[3]) if len(row) == 4 else 0.0))
    return cases