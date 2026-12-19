"""Bandwidth measurement helpers (Part 215, Part 122).

Converts observed bytes and elapsed time into MB/s and Gbps, refusing to report
a rate from a zero duration. Rates are derived, not guessed: a missing duration
returns None.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass(frozen=True)
class Rate:
    bytes_moved: int
    seconds: float
    mb_per_second: float
    gbps: float

    def as_dict(self) -> Dict[str, Any]:
        return {"bytes": self.bytes_moved, "seconds": round(self.seconds, 6),
                "mb_per_second": self.mb_per_second, "gbps": self.gbps}


def measure(bytes_moved: int, seconds: float) -> Rate:
    if bytes_moved < 0:
        raise ValueError("bytes must be non-negative")
    if seconds <= 0:
        raise ValueError("duration must be positive")
    mbps = round((bytes_moved / 1_000_000) / seconds, 4)
    gbps = round((bytes_moved * 8 / 1_000_000_000) / seconds, 6)
    return Rate(int(bytes_moved), float(seconds), mbps, gbps)


def effective(total_bytes: int, seconds: float, *,
              concurrency: int = 1) -> Optional[Dict[str, Any]]:
    if concurrency < 1:
        raise ValueError("concurrency must be >= 1")
    try:
        rate = measure(total_bytes, seconds)
    except ValueError:
        return None
    per_stream = round(rate.mb_per_second / concurrency, 4)
    return {"aggregate": rate.as_dict(), "per_stream_mb_per_second": per_stream}
