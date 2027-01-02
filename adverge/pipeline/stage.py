"""Stage pipeline (Part 319).

Runs stages in order and stops at the first failure. A stage that did not run is
reported, so an incomplete pipeline cannot look finished.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Sequence


def run(stages: Sequence[Callable[[Any], Any]], initial: Any = None) -> Dict[str, Any]:
    value = initial
    results: List[Dict[str, Any]] = []
    for index, stage in enumerate(stages):
        try:
            value = stage(value)
            results.append({"stage": index, "ok": True})
        except Exception as exc:
            results.append({"stage": index, "ok": False,
                            "error": "%s: %s" % (type(exc).__name__, exc)})
            break
    return {"ok": len(results) == len(stages)
            and all(row["ok"] for row in results),
            "stages": results, "value": value}
