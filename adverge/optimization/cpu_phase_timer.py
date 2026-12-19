"""Phase timing (Part 122, Part 215).

Times named phases with a monotonic clock and reports per-phase totals and
shares. Phases that never ran are absent, not zero, so a share calculation
cannot be padded by an unused phase.
"""
from __future__ import annotations

import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Dict, Iterator, List


@dataclass
class PhaseTimer:
    clock: Any = time.monotonic
    totals: Dict[str, float] = field(default_factory=dict)
    counts: Dict[str, int] = field(default_factory=dict)

    @contextmanager
    def phase(self, name: str) -> Iterator[None]:
        if not str(name).strip():
            raise ValueError("phase name is required")
        started = self.clock()
        try:
            yield
        finally:
            elapsed = max(0.0, self.clock() - started)
            self.totals[name] = round(self.totals.get(name, 0.0) + elapsed, 6)
            self.counts[name] = self.counts.get(name, 0) + 1

    def report(self) -> Dict[str, Any]:
        total = round(sum(self.totals.values()), 6)
        rows = [{"phase": name, "seconds": seconds,
                 "share": round(seconds / total, 4) if total else 0.0,
                 "runs": self.counts.get(name, 0)}
                for name, seconds in sorted(self.totals.items())]
        return {"total_seconds": total, "phases": rows,
                "slowest": max(rows, key=lambda row: row["seconds"]) if rows else None}
