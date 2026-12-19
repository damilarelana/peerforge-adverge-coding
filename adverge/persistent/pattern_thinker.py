"""Pattern thinker (Part 73).

Turns replayed thoughts into candidate patterns. A pattern needs at least two
occurrences; a single thought is reported as not yet a pattern.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def think(thoughts: Iterable[str], *, minimum: int = 2) -> Dict[str, Any]:
    if minimum < 2:
        raise ValueError("minimum must be >= 2")
    counts: Dict[str, int] = {}
    for thought in thoughts:
        key = str(thought).strip().lower()
        if key:
            counts[key] = counts.get(key, 0) + 1
    patterns = [{"text": text, "count": count}
                for text, count in sorted(counts.items(), key=lambda row: (-row[1], row[0]))
                if count >= minimum]
    return {"patterns": patterns, "count": len(patterns),
            "single": sorted(text for text, count in counts.items() if count < minimum)}
