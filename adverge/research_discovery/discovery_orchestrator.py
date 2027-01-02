"""Discovery orchestration (Part 60).

Runs discovery stages in order and stops at the first failure. A stage that did
not run is reported, so an incomplete cycle cannot look finished.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Mapping, Sequence

STAGES = ("query", "route", "admit", "extract", "integrate")


def run(stages: Mapping[str, Callable[[], Any]]) -> Dict[str, Any]:
    results: List[Dict[str, Any]] = []
    for name in STAGES:
        action = stages.get(name)
        if action is None:
            results.append({"stage": name, "state": "skipped"})
            continue
        try:
            value = action()
            results.append({"stage": name, "state": "done", "value": value})
        except Exception as exc:
            results.append({"stage": name, "state": "failed",
                            "error": "%s: %s" % (type(exc).__name__, exc)})
            break
    failed = [row["stage"] for row in results if row["state"] == "failed"]
    skipped = [row["stage"] for row in results if row["state"] == "skipped"]
    return {"stages": results, "failed": failed, "skipped": skipped,
            "ok": not failed and not skipped and len(results) == len(STAGES)}
