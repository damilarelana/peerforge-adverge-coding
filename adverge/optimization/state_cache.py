"""Versioned state cache (Part 122, Part 72).

Entries are valid only for the version they were computed at. A version bump
invalidates every entry; a read of a stale version is a miss, not stale data
returned as fresh.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Tuple


@dataclass
class StateCache:
    _version: int = 0
    _entries: Dict[str, Tuple[int, Any]] = field(default_factory=dict)
    hits: int = 0
    misses: int = 0

    @property
    def version(self) -> int:
        return self._version

    def bump(self, version: int | None = None) -> int:
        if version is not None and version < self._version:
            raise ValueError("version cannot move backwards")
        self._version = version if version is not None else self._version + 1
        return self._version

    def put(self, key: str, value: Any) -> None:
        if not key:
            raise ValueError("key is required")
        self._entries[key] = (self._version, value)

    def get(self, key: str) -> Any:
        row = self._entries.get(key)
        if row is None or row[0] != self._version:
            self.misses += 1
            return None
        self.hits += 1
        return row[1]

    def stats(self) -> Dict[str, Any]:
        live = sum(1 for version, _ in self._entries.values()
                   if version == self._version)
        return {"version": self._version, "entries": len(self._entries),
                "live": live, "hits": self.hits, "misses": self.misses}
