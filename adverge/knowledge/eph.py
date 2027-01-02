"""Ephemeral store (Part 43).

Hold-on-to-it-until-TTL entries. A read after expiry is a miss; the value is
removed on access rather than lingering.
"""
from __future__ import annotations

from typing import Any, Dict


class Ephemeral:
    def __init__(self, ttl_seconds: float = 60.0):
        if ttl_seconds <= 0:
            raise ValueError("ttl must be positive")
        self.ttl = ttl_seconds
        self._rows: Dict[str, Dict[str, Any]] = {}

    def put(self, key: str, value: Any, *, now: float) -> None:
        self._rows[key] = {"value": value, "at": float(now)}

    def get(self, key: str, *, now: float) -> Any:
        row = self._rows.get(key)
        if row is None or now - row["at"] > self.ttl:
            self._rows.pop(key, None)
            return None
        return row["value"]
