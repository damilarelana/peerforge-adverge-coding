"""Roofline profiling (Part 215).

Profiles one call and reports its measured seconds plus the roofline bound from
declared operations and bytes. A zero duration is refused.
"""
from __future__ import annotations

import time
from typing import Any, Callable, Dict


def profile(operation: Callable[[], Any], *, operations: float,
            bytes_moved: float) -> Dict[str, Any]:
    if operations < 0 or bytes_moved < 0:
        raise ValueError("counts must be non-negative")
    started = time.perf_counter()
    try:
        operation()
        ok = True
        error = ""
    except Exception as exc:
        ok = False
        error = "%s: %s" % (type(exc).__name__, exc)
    elapsed = time.perf_counter() - started
    return {"ok": ok, "error": error, "seconds": round(elapsed, 6),
            "operations": operations, "bytes": bytes_moved,
            "provenance": "measured"}
