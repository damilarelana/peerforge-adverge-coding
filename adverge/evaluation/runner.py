"""Evaluation runner (Part 35).

Runs a case set with a scorer and reports pass/fail counts. An empty case set is
`no_evidence`, not a pass.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Iterable, List


def run(cases: Iterable[Dict[str, Any]], scorer: Callable[[Dict[str, Any]], bool]) -> Dict[str, Any]:
    rows = [dict(case) for case in cases]
    if not rows:
        return {"cases": 0, "passed": 0, "failed": 0, "verdict": "no_evidence"}
    results = []
    for case in rows:
        try:
            ok = bool(scorer(case))
            error = ""
        except Exception as exc:
            ok = False
            error = "%s: %s" % (type(exc).__name__, exc)
        results.append({"id": case.get("id"), "ok": ok, "error": error})
    passed = sum(1 for row in results if row["ok"])
    return {"cases": len(rows), "passed": passed, "failed": len(rows) - passed,
            "verdict": "pass" if passed == len(rows) else "fail",
            "results": results}
