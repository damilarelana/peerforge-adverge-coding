"""Observatory orchestration (Part 227).

Runs collect -> analyse -> report and stops on the first failure. Missing stages
are reported, so a partial cycle is visible.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Mapping

STAGES = ("collect", "analyse", "report")


def run(stages: Mapping[str, Callable[[], Any]]) -> Dict[str, Any]:
    results = []
    for name in STAGES:
        action = stages.get(name)
        if action is None:
            results.append({"stage": name, "state": "skipped"})
            continue
        try:
            results.append({"stage": name, "state": "done", "value": action()})
        except Exception as exc:
            results.append({"stage": name, "state": "failed",
                            "error": "%s: %s" % (type(exc).__name__, exc)})
            break
    return {"stages": results,
            "ok": len(results) == len(STAGES)
            and all(row["state"] == "done" for row in results)}
