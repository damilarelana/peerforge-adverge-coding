"""Resource profiler (Part 122, Part 215).

Samples the process's own resource use so a run can report what it cost in
CPU and memory. Samples are observations with units; when a counter is
unavailable the field is None, not zero.
"""
from __future__ import annotations

import resource
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class Sample:
    ts: float
    cpu_user_seconds: Optional[float]
    cpu_system_seconds: Optional[float]
    max_rss_kb: Optional[int]
    wall_seconds: float

    def as_dict(self) -> Dict[str, Any]:
        return {"ts": round(self.ts, 4),
                "cpu_user_seconds": self.cpu_user_seconds,
                "cpu_system_seconds": self.cpu_system_seconds,
                "max_rss_kb": self.max_rss_kb,
                "wall_seconds": round(self.wall_seconds, 4)}


def _usage() -> tuple[Optional[float], Optional[float]]:
    try:
        usage = resource.getrusage(resource.RUSAGE_SELF)
    except (AttributeError, OSError):
        return None, None
    return round(usage.ru_utime, 4), round(usage.ru_stime, 4)


def sample(*, started_at: Optional[float] = None) -> Sample:
    user, system = _usage()
    try:
        rss: Optional[int] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    except (AttributeError, OSError):
        rss = None
    now = time.time()
    return Sample(now, user, system, rss,
                  (now - started_at) if started_at else 0.0)


def profile(operation) -> Dict[str, Any]:
    """Run ``operation`` and report the resource delta it caused."""
    before = sample()
    started = time.monotonic()
    try:
        value = operation()
        ok = True
        error = ""
    except Exception as exc:
        value = None
        ok = False
        error = "%s: %s" % (type(exc).__name__, exc)
    wall = time.monotonic() - started
    after = sample()
    return {"ok": ok, "error": error, "value": value, "wall_seconds": round(wall, 4),
            "cpu_user_delta": round((after.cpu_user_seconds or 0.0)
                                    - (before.cpu_user_seconds or 0.0), 4),
            "cpu_system_delta": round((after.cpu_system_seconds or 0.0)
                                      - (before.cpu_system_seconds or 0.0), 4),
            "max_rss_kb": after.max_rss_kb, "sample": after.as_dict()}
