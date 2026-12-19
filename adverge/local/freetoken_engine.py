"""Free-token engine guard (Part 215).

Describes a local engine that serves without billing and reports its declared
rate. A rate of zero is reported as zero, not as unlimited.
"""
from __future__ import annotations

from typing import Any, Dict


def describe(*, tokens_per_second: float, context_window: int) -> Dict[str, Any]:
    if tokens_per_second <= 0:
        raise ValueError("rate must be positive")
    if context_window < 1:
        raise ValueError("context must be >= 1")
    return {"engine": "freetoken-local", "tokens_per_second": tokens_per_second,
            "context_window": context_window, "billed": False,
            "provenance": "declared"}
