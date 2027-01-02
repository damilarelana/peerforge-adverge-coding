"""Capacity scheduling (Part 133).

Assigns work to slots up to a concurrency cap. Work beyond capacity is queued and
reported; it is not dropped.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


def schedule(tasks: Iterable[str], *, capacity: int) -> Dict[str, Any]:
    if capacity < 1:
        raise ValueError("capacity must be >= 1")
    rows = [str(task) for task in tasks]
    started = rows[:capacity]
    queued = rows[capacity:]
    return {"started": started, "queued": queued,
            "capacity": capacity, "complete": not queued}
