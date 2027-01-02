"""Doctor extension checks (Part 357).

Runs named checks and returns pass/fail with reasons. A check that raises is a
failure with the error, not a skip.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Mapping


def run(checks: Mapping[str, Callable[[], bool]]) -> Dict[str, Any]:
    results = []
    for name in sorted(checks):
        try:
            ok = bool(checks[name]())
            results.append({"check": name, "ok": ok, "error": ""})
        except Exception as exc:
            results.append({"check": name, "ok": False,
                            "error": "%s: %s" % (type(exc).__name__, exc)})
    failed = [row["check"] for row in results if not row["ok"]]
    return {"checks": len(results), "failed": failed,
            "ok": bool(results) and not failed, "results": results}
