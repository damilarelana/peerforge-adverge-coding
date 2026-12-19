"""Stage state cache (Part 122).

Caches a stage's output keyed by stage and input digest. A different digest is a
miss; stale output is never returned for new input.
"""
from __future__ import annotations

from typing import Any, Dict

from adverge.security.canonical import sha256_hex


class StageCache:
    def __init__(self) -> None:
        self._rows: Dict[str, Dict[str, Any]] = {}
        self.hits = 0
        self.misses = 0

    def get(self, stage: str, input_value: Any) -> Any:
        key = "%s:%s" % (stage, sha256_hex(repr(input_value))[:16])
        row = self._rows.get(key)
        if row is None:
            self.misses += 1
            return None
        self.hits += 1
        return row["value"]

    def put(self, stage: str, input_value: Any, value: Any) -> None:
        key = "%s:%s" % (stage, sha256_hex(repr(input_value))[:16])
        self._rows[key] = {"value": value}

    def stats(self) -> Dict[str, int]:
        return {"entries": len(self._rows), "hits": self.hits,
                "misses": self.misses}
