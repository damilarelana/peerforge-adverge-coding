"""Adaptive pool selection (Part 125, Part 69).

Selection is a Laplace-smoothed success rate over recorded outcomes. A key with
no history has the prior, so exploration happens naturally; a key that keeps
failing is not banned, it simply loses on rate until it recovers.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional

PRIOR = 1.0


@dataclass
class PoolStats:
    successes: int = 0
    attempts: int = 0
    last_error: str = ""

    def rate(self) -> float:
        return round((self.successes + PRIOR) / (self.attempts + 2 * PRIOR), 4)

    def as_dict(self) -> Dict[str, Any]:
        return {"successes": self.successes, "attempts": self.attempts,
                "rate": self.rate(), "last_error": self.last_error}


class AdaptivePool:
    def __init__(self, keys: Iterable[str] = ()):
        self._stats: Dict[str, PoolStats] = {str(key): PoolStats() for key in keys}
        self._lock = __import__("threading").RLock()

    def record(self, key: str, ok: bool, *, error: str = "") -> PoolStats:
        with self._lock:
            stats = self._stats.setdefault(str(key), PoolStats())
            stats.attempts += 1
            if ok:
                stats.successes += 1
            else:
                stats.last_error = error[:200]
            return stats

    def choose(self, candidates: Optional[Iterable[str]] = None) -> Optional[str]:
        with self._lock:
            keys = [str(key) for key in (candidates if candidates is not None
                                         else self._stats)]
            keys = [key for key in keys if key]
            if not keys:
                return None
            keys.sort(key=lambda key: (
                -self._stats.get(key, PoolStats()).rate(),
                self._stats.get(key, PoolStats()).attempts,
                key))
            return keys[0]

    def ranked(self, candidates: Optional[Iterable[str]] = None) -> List[Dict[str, Any]]:
        with self._lock:
            keys = [str(key) for key in (candidates if candidates is not None
                                         else self._stats)]
            rows = [{"key": key, **self._stats.get(key, PoolStats()).as_dict()}
                    for key in keys]
        rows.sort(key=lambda row: (-row["rate"], row["attempts"], row["key"]))
        return rows

    def best(self) -> Optional[str]:
        return self.choose()

    def snapshot(self) -> Dict[str, Any]:
        return {key: stats.as_dict() for key, stats in sorted(self._stats.items())}