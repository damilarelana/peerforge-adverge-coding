"""Deterministic profiler wrapper (Part 122).

Wraps cProfile over a callable and returns the top functions by cumulative time
from the actual run. An empty profile is reported as such, not as `no hotspots`.
"""
from __future__ import annotations

import cProfile
import io
import pstats
from dataclasses import dataclass
from typing import Any, Callable, Dict, List


@dataclass
class ProfileReport:
    ok: bool
    error: str
    top: List[Dict[str, Any]]
    total_calls: int
    value: Any = None

    def as_dict(self) -> Dict[str, Any]:
        return {"ok": self.ok, "error": self.error, "top": self.top,
                "total_calls": self.total_calls}


def profile(function: Callable[[], Any], *, limit: int = 10) -> ProfileReport:
    if limit < 1:
        raise ValueError("limit must be >= 1")
    profiler = cProfile.Profile()
    value = None
    error = ""
    ok = True
    try:
        value = profiler.runcall(function)
    except Exception as exc:
        ok = False
        error = "%s: %s" % (type(exc).__name__, exc)
    stream = io.StringIO()
    stats = pstats.Stats(profiler, stream=stream).sort_stats("cumulative")
    stream.truncate(0)
    stream.seek(0)
    stats.print_stats(limit)
    rows: List[Dict[str, Any]] = []
    for (filename, line, name), values in stats.stats.items():
        calls, _nonrecursive, total, cumulative = values[:4]
        rows.append({"function": name, "file": filename.rsplit("/", 1)[-1],
                     "line": line, "calls": calls,
                     "cumulative": round(cumulative, 6)})
    rows.sort(key=lambda row: (-row["cumulative"], row["function"]))
    return ProfileReport(ok, error, rows[:limit],
                         sum(row["calls"] for row in rows), value)
