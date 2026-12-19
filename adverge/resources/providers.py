"""Resource providers (Part 133).

Declares providers with capacity and health; selection prefers healthy providers
with spare capacity. An unhealthy provider is skipped and named.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def select(providers: Iterable[Mapping[str, Any]], *, need: int = 1) -> Dict[str, Any]:
    rows = [dict(provider) for provider in providers]
    ready = [row for row in rows if row.get("healthy", True)
             and int(row.get("capacity", 0)) >= need]
    if not ready:
        return {"chosen": None, "reason": "no provider with capacity",
                "skipped": [row.get("id") for row in rows]}
    ready.sort(key=lambda row: (-int(row.get("capacity", 0)), str(row.get("id"))))
    return {"chosen": ready[0]["id"], "capacity": ready[0]["capacity"]}
