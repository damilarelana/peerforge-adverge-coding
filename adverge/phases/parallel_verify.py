"""Parallel verification (Part 215, Part 12).

Runs independent checks concurrently with a bounded pool and combines their
outcomes: any failure fails, a timeout fails, and a missing result fails. The
report names which checks failed; it never returns a bare boolean.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Mapping

from adverge.performance.parallel import map_bounded


def run(checks: Mapping[str, Callable[[], Any]], *, workers: int = 4) -> Dict[str, Any]:
    names = sorted(checks)

    def invoke(name: str) -> Dict[str, Any]:
        try:
            value = checks[name]()
        except Exception as exc:
            return {"check": name, "ok": False,
                    "error": "%s: %s" % (type(exc).__name__, exc)}
        return {"check": name, "ok": bool(value), "value": value, "error": ""}

    batch = map_bounded(invoke, names, workers=workers)
    rows: List[Dict[str, Any]] = []
    for item in batch.items:
        if item.ok:
            rows.append(item.value)
        else:
            rows.append({"check": names[item.index], "ok": False,
                         "error": item.error})
    rows.sort(key=lambda row: row["check"])
    failed = [row["check"] for row in rows if not row["ok"]]
    return {"checks": len(rows), "failed": failed, "results": rows,
            "ok": bool(rows) and not failed}
