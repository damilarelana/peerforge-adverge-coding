"""Gap task generation (Part 35).

Turns a gap into a benchmark task with an explicit acceptance criterion. A gap
without a statement is refused.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def generate(gap: str, *, criteria: Iterable[str]) -> Dict[str, Any]:
    if not str(gap).strip():
        raise ValueError("gap is required")
    rows = [str(item) for item in criteria if str(item).strip()]
    return {"gap": gap, "criteria": rows, "task": "close: %s" % gap,
            "ready": bool(rows)}
