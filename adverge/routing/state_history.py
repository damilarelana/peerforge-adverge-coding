"""Routing state history (Part 125).

Records each routing state with a version and answers "what was in force at
time T". A missing record is `None`, never the current state assumed backwards.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class StateHistory:
    entries: List[Dict[str, Any]] = field(default_factory=list)
    _version: int = 0

    def record(self, mapping: Dict[str, str], *, ts: str) -> Dict[str, Any]:
        if not str(ts).strip():
            raise ValueError("timestamp is required")
        self._version += 1
        row = {"version": self._version, "ts": str(ts),
               "mapping": dict(mapping)}
        self.entries.append(row)
        return row

    def at(self, ts: str) -> Dict[str, Any] | None:
        eligible = [row for row in self.entries if row["ts"] <= str(ts)]
        return eligible[-1] if eligible else None

    def latest(self) -> Dict[str, Any] | None:
        return self.entries[-1] if self.entries else None
