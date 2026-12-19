"""Bounded TTL cache (Part 119).

A general-purpose memo cache with a hard entry cap and a per-entry deadline.
It is deliberately not the decision cache: decision_cache memoises exact
decisions by canonical key, this caches arbitrary computed values.

Both bounds are enforced on write, so `stats()` never reports more entries than
`max_entries`. A hit refreshes recency, never the deadline, so a value cannot be
kept alive forever by re-reading it.
"""
from __future__ import annotations

import functools
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Hashable, Optional, Tuple

from adverge.security.canonical import canonical_json


@dataclass
class CacheStats:
    hits: int = 0
    misses: int = 0
    evictions: int = 0
    expirations: int = 0
    inserts: int = 0

    @property
    def lookups(self) -> int:
        return self.hits + self.misses

    @property
    def hit_rate(self) -> float:
        return round(self.hits / self.lookups, 4) if self.lookups else 0.0

    def as_dict(self) -> Dict[str, Any]:
        return {"hits": self.hits, "misses": self.misses,
                "evictions": self.evictions, "expirations": self.expirations,
                "inserts": self.inserts, "lookups": self.lookups,
                "hit_rate": self.hit_rate}


def cache_key(*parts: Any) -> str:
    """A stable string key for any JSON-serialisable parts."""
    return canonical_json(list(parts))


class TTLCache:
    def __init__(self, *, max_entries: int = 256,
                 ttl_seconds: float = 300.0, clock: Callable[[], float] = time.monotonic):
        if max_entries < 1:
            raise ValueError("max_entries must be >= 1")
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        self.max_entries = int(max_entries)
        self.ttl = float(ttl_seconds)
        self._clock = clock
        self._store: "OrderedDict[str, Tuple[float, Any]]" = OrderedDict()
        self.stats = CacheStats()

    def get(self, key: str, default: Any = None) -> Any:
        entry = self._store.get(key)
        if entry is None:
            self.stats.misses += 1
            return default
        expires_at, value = entry
        if self._clock() >= expires_at:
            del self._store[key]
            self.stats.expirations += 1
            self.stats.misses += 1
            return default
        self._store.move_to_end(key)
        self.stats.hits += 1
        return value

    def set(self, key: str, value: Any, *, ttl_seconds: Optional[float] = None) -> None:
        ttl = self.ttl if ttl_seconds is None else float(ttl_seconds)
        if ttl <= 0:
            raise ValueError("ttl_seconds must be positive")
        self._store[key] = (self._clock() + ttl, value)
        self._store.move_to_end(key)
        self.stats.inserts += 1
        while len(self._store) > self.max_entries:
            self._store.popitem(last=False)
            self.stats.evictions += 1

    def get_or_compute(self, key: str, compute: Callable[[], Any] | None = None, **kwargs: Any) -> Any:
        if compute is None:
            raise TypeError("compute is required")
        missing = object()
        cached = self.get(key, missing)
        if cached is not missing:
            return cached
        value = compute()
        self.set(key, value, **kwargs)
        return value

    def invalidate(self, key: str) -> bool:
        return self._store.pop(key, None) is not None

    def clear(self) -> None:
        self._store.clear()

    def __len__(self) -> int:
        return len(self._store)

    def purge_expired(self) -> int:
        now = self._clock()
        stale = [key for key, (expires_at, _) in self._store.items() if now >= expires_at]
        for key in stale:
            del self._store[key]
            self.stats.expirations += 1
        return len(stale)


def memoize(cache: TTLCache, *, key: Optional[Callable[..., str]] = None):
    """Decorator: cache a pure function's result under a stable key."""
    def decorator(function: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(function)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            parts = key(*args, **kwargs) if key else cache_key(list(args), kwargs)
            return cache.get_or_compute(parts, lambda: function(*args, **kwargs))
        wrapper.cache = cache  # type: ignore[attr-defined]
        return wrapper
    return decorator
