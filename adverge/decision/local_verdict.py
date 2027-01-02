"""Local verdict assembly (Part 34).

Combines per-check outcomes into one verdict: any fail rejects, any defer defers,
and all pass accepts. The counts are reported with the verdict.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def assemble(checks: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    rows = [dict(row) for row in checks]
    failed = [row.get("id") for row in rows if row.get("outcome") == "fail"]
    deferred = [row.get("id") for row in rows if row.get("outcome") == "defer"]
    if not rows:
        return {"verdict": "defer", "reason": "no checks", "failed": [], "deferred": []}
    if failed:
        return {"verdict": "reject", "reason": "failed checks", "failed": failed,
                "deferred": deferred}
    if deferred:
        return {"verdict": "defer", "reason": "unresolved checks",
                "failed": failed, "deferred": deferred}
    return {"verdict": "accept", "reason": "all checks passed", "failed": [],
            "deferred": []}
