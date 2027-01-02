"""Batched writer (Part 124).

Writes arrive one at a time and leave in batches. The writer flushes at a bound,
deduplicates by a declared key, and reports duplicates instead of silently
collapsing them. A failed flush keeps the batch pending so a caller can retry.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

Sink = Callable[[List[Dict[str, Any]]], None]


class BatchWriter:
    def __init__(self, sink: Sink, *, max_batch: int = 100,
                 key: str = "id"):
        if not callable(sink):
            raise TypeError("sink must be callable")
        if max_batch < 1:
            raise ValueError("max_batch must be >= 1")
        self._sink = sink
        self.max_batch = int(max_batch)
        self.key = key
        self._pending: List[Dict[str, Any]] = []
        self._seen: set[str] = set()
        self.written = 0
        self.duplicates = 0
        self.flushes = 0
        self.failed_flushes = 0

    def add(self, record: Dict[str, Any]) -> bool:
        """Queue a record; False when it was a duplicate."""
        identity = str(record.get(self.key, ""))
        if identity:
            if identity in self._seen:
                self.duplicates += 1
                return False
            self._seen.add(identity)
        self._pending.append(dict(record))
        if len(self._pending) >= self.max_batch:
            self.flush()
        return True

    def flush(self) -> int:
        if not self._pending:
            return 0
        batch = list(self._pending)
        try:
            self._sink(batch)
        except Exception:
            self.failed_flushes += 1
            raise
        self._pending.clear()
        self.written += len(batch)
        self.flushes += 1
        return len(batch)

    def close(self) -> int:
        return self.flush()

    def pending(self) -> int:
        return len(self._pending)

    def stats(self) -> Dict[str, int]:
        return {"written": self.written, "pending": len(self._pending),
                "duplicates": self.duplicates, "flushes": self.flushes,
                "failed_flushes": self.failed_flushes}