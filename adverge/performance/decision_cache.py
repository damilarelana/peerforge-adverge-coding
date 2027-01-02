"""Exact decision cache (Part 242, Jevcache pattern).

Memoisation only where the key is exact and the value is cheap to reproduce:
same canonical inputs, same decision. Entries expire; the cache is bounded by
count and evicts LRU; a miss is a miss, never a stale guess.
"""
from __future__ import annotations

import time
from collections import OrderedDict
from typing import Any, Callable, Dict, Optional, Tuple

from adverge.security.canonical import canonical_json


class DecisionCache:
    def __init__(self, *, max_entries: int = 256, ttl_seconds: float = 300.0,
                 clock=time.monotonic):
        if max_entries < 1:
            raise ValueError("max_entries must be >= 1")
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        self.max_entries = max_entries
        self.ttl = float(ttl_seconds)
        self._clock = clock
        self._store: "OrderedDict[str, Tuple[float, Any]]" = OrderedDict()
        self.hits = 0
        self.misses = 0
        self.evictions = 0

    @staticmethod
    def key(parts: Any) -> str:
        return canonical_json(parts)

    def get(self, parts: Any) -> Optional[Any]:
        key = self.key(parts)
        entry = self._store.get(key)
        if entry is None:
            self.misses += 1
            return None
        expires_at, value = entry
        if self._clock() >= expires_at:
            del self._store[key]
            self.misses += 1
            return None
        self._store.move_to_end(key)
        self.hits += 1
        return value

    def put(self, parts: Any, value: Any) -> None:
        key = self.key(parts)
        self._store[key] = (self._clock() + self.ttl, value)
        self._store.move_to_end(key)
        while len(self._store) > self.max_entries:
            self._store.popitem(last=False)
            self.evictions += 1

    def get_or_compute(self, parts: Any, compute: Callable[[], Any]) -> Any:
        cached = self.get(parts)
        if cached is not None:
            return cached
        value = compute()
        self.put(parts, value)
        return value

    def invalidate(self, parts: Any) -> bool:
        return self._store.pop(self.key(parts), None) is not None

    def clear(self) -> None:
        self._store.clear()

    def stats(self) -> Dict[str, Any]:
        total = self.hits + self.misses
        return {"entries": len(self._store), "hits": self.hits,
                "misses": self.misses, "evictions": self.evictions,
                "hit_rate": round(self.hits / total, 4) if total else 0.0}