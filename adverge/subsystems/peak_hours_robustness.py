"""Peak-hour robustness (Part 127, Part 215).

Backoff under load: attempts grow, jitter is seeded, and peak windows widen the
wait. The schedule is derived from an hour plus a seed, so the same inputs give
the same waits (REPRO-1).
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List

PEAK_HOURS = (9, 10, 11, 13, 14, 15, 16)
BASE_SECONDS = 1.0
MAX_SECONDS = 300.0


@dataclass(frozen=True)
class Backoff:
    attempt: int
    seconds: float
    peak: bool
    seed: int

    def as_dict(self) -> Dict[str, Any]:
        return {"attempt": self.attempt, "seconds": self.seconds,
                "peak": self.peak, "seed": self.seed}


def is_peak(hour: int) -> bool:
    if not 0 <= hour <= 23:
        raise ValueError("hour must be in 0..23")
    return hour in PEAK_HOURS


def backoff(attempt: int, *, hour: int = 12, seed: int = 42,
            peak_multiplier: float = 2.0) -> Backoff:
    if attempt < 1:
        raise ValueError("attempt must be >= 1")
    if peak_multiplier < 1.0:
        raise ValueError("peak_multiplier must be >= 1")
    peak = is_peak(hour)
    base = min(MAX_SECONDS, BASE_SECONDS * (2 ** (attempt - 1)))
    if peak:
        base = min(MAX_SECONDS, base * float(peak_multiplier))
    jitter = random.Random(seed + attempt).random() * 0.25
    seconds = round(min(MAX_SECONDS, base * (1.0 + jitter)), 4)
    return Backoff(attempt, seconds, peak, seed)


def schedule(attempts: int, *, hour: int = 12, seed: int = 42) -> List[Dict[str, Any]]:
    if attempts < 0:
        raise ValueError("attempts must be non-negative")
    return [backoff(index, hour=hour, seed=seed).as_dict()
            for index in range(1, attempts + 1)]
