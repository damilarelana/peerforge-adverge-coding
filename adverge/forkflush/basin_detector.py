"""Basin detection (Part 325).

Detects when branches settle into the same basin by final score. A basin with
one member is not a basin; the minimum is explicit.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def detect(scores: Mapping[str, float], *, buckets: int = 5,
           minimum: int = 2) -> Dict[str, Any]:
    if buckets < 1 or minimum < 2:
        raise ValueError("buckets must be >= 1 and minimum >= 2")
    groups: Dict[int, list] = {}
    for name, score in sorted(scores.items()):
        bucket = min(buckets - 1, max(0, int(float(score) * buckets)))
        groups.setdefault(bucket, []).append(name)
    basins = [{"bucket": bucket, "members": members}
              for bucket, members in sorted(groups.items()) if len(members) >= minimum]
    return {"branches": len(scores), "basins": basins,
            "detected": bool(basins)}
