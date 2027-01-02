"""Workspace prefetch (Part 122).

Chooses the files to prefetch from access history, bounded by a budget. A file
already seen is not prefetched again.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


def plan(history: Iterable[str], *, budget: int = 5) -> Dict[str, Any]:
    if budget < 1:
        raise ValueError("budget must be >= 1")
    rows = list(history)
    last = rows[-1] if rows else None
    counts: Dict[str, int] = {}
    for path in rows:
        counts[path] = counts.get(path, 0) + 1
    ranked = sorted(counts, key=lambda path: (-counts[path], path))
    chosen = [path for path in ranked if path != last][:budget]
    return {"last": last, "prefetch": chosen, "count": len(chosen)}
