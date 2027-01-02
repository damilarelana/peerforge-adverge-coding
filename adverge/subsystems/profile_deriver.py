"""Profile derivation (Part 215, Part 236).

Derives an execution profile (concurrency, timeout, retries) from declared
settings, clamped to safe bounds. Every field says whether it was declared or
derived, so a default is never presented as a measurement.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Mapping

BOUNDS = {
    "concurrency": (1, 16),
    "timeout_seconds": (5, 3600),
    "retries": (0, 5),
    "chunk_bytes": (1024, 8 * 1024 * 1024),
}
DEFAULTS = {"concurrency": 4, "timeout_seconds": 120, "retries": 2,
            "chunk_bytes": 256 * 1024}


def _clamp(name: str, value: Any) -> int:
    low, high = BOUNDS[name]
    try:
        number = int(value)
    except (TypeError, ValueError):
        return DEFAULTS[name]
    return max(low, min(high, number))


def derive(settings: Mapping[str, Any] | None) -> Dict[str, Any]:
    source = dict(settings or {})
    profile: Dict[str, Any] = {}
    provenance: Dict[str, str] = {}
    for name, default in DEFAULTS.items():
        if name in source:
            profile[name] = _clamp(name, source[name])
            provenance[name] = "declared"
        else:
            profile[name] = default
            provenance[name] = "derived"
    profile["provenance"] = provenance
    clamped = []
    for name in DEFAULTS:
        if name not in source:
            continue
        try:
            raw = int(source[name])
        except (TypeError, ValueError):
            clamped.append(name)
            continue
        if profile[name] != raw:
            clamped.append(name)
    profile["clamped"] = sorted(clamped)
    return profile
