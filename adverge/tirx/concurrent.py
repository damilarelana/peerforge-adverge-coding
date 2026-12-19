"""Concurrent TIRX calls (Part 251).

Runs tool calls with a bounded pool and preserves input order. A failing call
yields a failed result rather than cancelling the batch.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Sequence

from adverge.performance.parallel import map_bounded


def run(calls: Sequence[Callable[[], Any]], *, workers: int = 4) -> Dict[str, Any]:
    batch = map_bounded(lambda fn: fn(), list(calls), workers=workers)
    rows: List[Dict[str, Any]] = []
    for item in batch.items:
        if item.ok:
            rows.append({"ok": True, "value": item.value, "error": ""})
        else:
            rows.append({"ok": False, "value": None, "error": item.error})
    return {"ok": batch.ok, "results": rows, "failed": len(batch.failures())}
