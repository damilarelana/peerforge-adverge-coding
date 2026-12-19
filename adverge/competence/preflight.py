"""Preflight checks (Part 33).

Checks the things that must hold before a run starts: config, provider keys,
writable state, and a free port. Each check reports pass/fail/unknown; the
summary fails on any failure and never claims pass while a check is unknown.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Mapping


def run(checks: Mapping[str, Callable[[], bool]]) -> Dict[str, Any]:
    results: List[Dict[str, Any]] = []
    for name in sorted(checks):
        try:
            value = checks[name]()
            state = "pass" if value else "fail"
            error = ""
        except Exception as exc:
            state = "unknown"
            error = "%s: %s" % (type(exc).__name__, exc)
        results.append({"check": name, "state": state, "error": error})
    failed = [row["check"] for row in results if row["state"] == "fail"]
    unknown = [row["check"] for row in results if row["state"] == "unknown"]
    return {"checks": len(results), "failed": failed, "unknown": unknown,
            "ok": bool(results) and not failed and not unknown,
            "results": results}
