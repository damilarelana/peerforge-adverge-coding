"""Override set (Part 125, Part 352).

Loads overrides from rows, applies them in order, and reports which replaced
which. The last write wins, and the replaced value is kept in the receipt so a
change can be explained.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping


def merge(rows: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    current: Dict[str, Dict[str, Any]] = {}
    history: List[Dict[str, Any]] = []
    for row in rows:
        harness = str(row.get("harness", "")).strip()
        provider = str(row.get("provider", "")).strip()
        if not harness or not provider:
            raise ValueError("harness and provider are required")
        previous = current.get(harness)
        if previous:
            history.append({"harness": harness, "from": previous["provider"],
                            "to": provider})
        current[harness] = {"harness": harness, "provider": provider,
                            "model": str(row.get("model", "")),
                            "reason": str(row.get("reason", ""))}
    return {"mappings": current, "history": history, "count": len(current)}
