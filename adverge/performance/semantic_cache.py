"""Approximate-semantic cache (Part 242, Part 119).

A cache hit is only claimed when the difference is small enough to be
defensible. Without an embedding model the similarity is token-set Jaccard over
a normalised query; the threshold is explicit, a hit records the similarity, and
anything below it is a miss. There is no silent fuzzy match.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

STOPWORDS = {"the", "a", "an", "and", "or", "of", "to", "for", "in", "on",
             "with", "is", "are", "be", "this", "that", "it"}
DEFAULT_THRESHOLD = 0.85


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def tokens(text: str) -> set:
    words = re.findall(r"[a-z0-9_]+", normalise(text))
    return {word for word in words if word not in STOPWORDS}


def similarity(left: str, right: str) -> float:
    a, b = tokens(left), tokens(right)
    if not a or not b:
        return 0.0
    return round(len(a & b) / len(a | b), 4)


@dataclass
class SemanticCache:
    threshold: float = DEFAULT_THRESHOLD
    max_entries: int = 128
    ttl_seconds: float = 300.0
    clock: Callable[[], float] = time.monotonic
    _entries: List[Tuple[str, Any, float]] = field(default_factory=list)
    hits: int = 0
    misses: int = 0
    evictions: int = 0

    def __post_init__(self) -> None:
        if not 0.0 < self.threshold <= 1.0:
            raise ValueError("threshold must be in (0, 1]")
        if self.max_entries < 1:
            raise ValueError("max_entries must be >= 1")

    def get(self, query: str) -> Optional[Tuple[Any, float]]:
        now = self.clock()
        self._expire(now)
        best: Optional[Tuple[Any, float]] = None
        for stored, value, _ in reversed(self._entries):
            score = similarity(query, stored)
            if score >= self.threshold and (best is None or score > best[1]):
                best = (value, score)
                break
        if best is None:
            self.misses += 1
        else:
            self.hits += 1
        return best

    def put(self, query: str, value: Any) -> None:
        self._entries.append((normalise(query), value, self.clock()))
        while len(self._entries) > self.max_entries:
            self._entries.pop(0)
            self.evictions += 1

    def _expire(self, now: float) -> None:
        self._entries = [row for row in self._entries
                         if now - row[2] < self.ttl_seconds]

    def stats(self) -> Dict[str, Any]:
        total = self.hits + self.misses
        return {"entries": len(self._entries), "hits": self.hits,
                "misses": self.misses, "evictions": self.evictions,
                "hit_rate": round(self.hits / total, 4) if total else 0.0,
                "threshold": self.threshold}
