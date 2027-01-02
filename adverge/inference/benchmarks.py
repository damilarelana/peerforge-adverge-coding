"""Inference benchmarks (Part 215).

Runs a callable for N measured iterations and reports tokens/second from counted
output. Zero iterations raises; the rate is derived, not claimed.
"""
from __future__ import annotations

import time
from typing import Any, Callable, Dict


def run(function: Callable[[], int], *, iterations: int = 10) -> Dict[str, Any]:
    if iterations < 1:
        raise ValueError("iterations must be >= 1")
    produced = 0
    started = time.perf_counter()
    for _ in range(iterations):
        produced += int(function())
    elapsed = time.perf_counter() - started
    return {"iterations": iterations, "tokens": produced,
            "seconds": round(elapsed, 6),
            "tokens_per_second": round(produced / elapsed, 3) if elapsed else None,
            "provenance": "measured"}
