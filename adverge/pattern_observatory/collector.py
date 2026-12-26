"""Observatory collector (Part 227).

Collects observed patterns with counts. A duplicate id increments its count; it
does not overwrite the previous observation.
"""
from __future__ import annotations

from typing import Any, Dict, List


class Collector:
    def __init__(self) -> None:
        self._rows: Dict[str, Dict[str, Any]] = {}

    def observe(self, pattern_id: str, *, kind: str = "unknown") -> Dict[str, Any]:
        if not pattern_id.strip():
            raise ValueError("pattern id is required")
        row = self._rows.setdefault(pattern_id, {"id": pattern_id, "kind": kind,
                                                 "count": 0})
        row["count"] += 1
        return dict(row)

    def rows(self) -> List[Dict[str, Any]]:
        return sorted((dict(row) for row in self._rows.values()),
                      key=lambda row: (-row["count"], row["id"]))
