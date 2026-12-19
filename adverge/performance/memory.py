"""Memory observation (Part 122).

Samples process RSS and reports a delta. An unavailable counter is None.
"""
from __future__ import annotations

from typing import Any, Dict, Optional


def _rss() -> Optional[int]:
    try:
        import resource
        return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    except (AttributeError, OSError, ImportError):
        return None


def sample() -> Dict[str, Any]:
    return {"max_rss_kb": _rss()}


def delta(before: Dict[str, Any], after: Dict[str, Any]) -> Dict[str, Any]:
    a, b = before.get("max_rss_kb"), after.get("max_rss_kb")
    if a is None or b is None:
        return {"delta_kb": None, "observed": False}
    return {"delta_kb": int(b) - int(a), "observed": True}
