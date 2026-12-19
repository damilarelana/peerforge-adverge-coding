"""Frequency/recency prefetch queue (Part 215).

Prefetch is a guess, so it is accounted as one: every guess is recorded as a
hit or a miss, and the queue never exceeds its budget. Eviction is by lowest
score, so a stale guess does not crowd out a hot one forever.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Dict, Hashable, List, Optional

RECENCY_BONUS = 2.0


@dataclass
class Prefetcher:
    budget: int = 8
    _frequency: Counter = field(default_factory=Counter)
    _last_seen: Dict[Hashable, int] = field(default_factory=dict)
    _tick: int = 0
    _queue: List[Hashable] = field(default_factory=list)
    hits: int = 0
    misses: int = 0
    prefetched: int = 0

    def __post_init__(self) -> None:
        if self.budget < 1:
            raise ValueError("budget must be >= 1")

    def observe(self, key: Hashable, *, prefetched: bool = False) -> None:
        self._tick += 1
        self._frequency[key] += 1
        self._last_seen[key] = self._tick
        if key in self._queue:
            self._queue.remove(key)
            if prefetched:
                self.hits += 1
        elif prefetched:
            self.misses += 1

    def candidates(self, *, exclude: Optional[set] = None) -> List[Hashable]:
        exclude = exclude or set()
        scored = []
        for key, count in self._frequency.items():
            if key in exclude:
                continue
            score = count + RECENCY_BONUS * (self._last_seen.get(key, 0) / max(1, self._tick))
            scored.append((score, str(key), key))
        scored.sort(key=lambda row: (-row[0], row[1]))
        return [row[2] for row in scored]

    def fill(self, *, exclude: Optional[set] = None) -> List[Hashable]:
        self._queue = self.candidates(exclude=exclude)[:self.budget]
        self.prefetched += len(self._queue)
        return list(self._queue)

    def queue(self) -> List[Hashable]:
        return list(self._queue)

    def stats(self) -> Dict[str, Any]:
        total = self.hits + self.misses
        return {"budget": self.budget, "queue": len(self._queue),
                "prefetched": self.prefetched, "hits": self.hits,
                "misses": self.misses,
                "hit_rate": round(self.hits / total, 4) if total else 0.0}
