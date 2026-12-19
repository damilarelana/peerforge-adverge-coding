"""Health preflight (Part 33).

Runs health checks and summarises: any failure blocks; an unknown check blocks
too. The reasons are named.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Mapping


def run(checks: Mapping[str, Callable[[], bool]]) -> Dict[str, Any]:
    results = []
    for name in sorted(checks):
        try:
            ok = bool(checks[name]())
            results.append({"check": name, "state": "pass" if ok else "fail"})
        except Exception as exc:
            results.append({"check": name, "state": "unknown",
                            "error": "%s: %s" % (type(exc).__name__, exc)})
    blocked = [row["check"] for row in results if row["state"] != "pass"]
    return {"checks": len(results), "blocked": blocked,
            "ok": bool(results) and not blocked, "results": results}
