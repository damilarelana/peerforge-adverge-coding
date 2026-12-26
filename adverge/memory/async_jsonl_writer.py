"""Buffered JSONL writer (Part 123).

Appending one line per event with an fsync per line is safe and slow. This
writer buffers to a threshold, flushes deterministically, and keeps the final
newline invariant so a reader never sees a torn record.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Dict, List


class JsonlWriter:
    def __init__(self, path: Path | str, *, flush_every: int = 32):
        if flush_every < 1:
            raise ValueError("flush_every must be >= 1")
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.flush_every = int(flush_every)
        self._buffer: List[str] = []
        self._lock = threading.Lock()
        self.written = 0
        self.flushes = 0

    def write(self, record: Dict[str, Any]) -> None:
        line = json.dumps(record, sort_keys=True) + "\n"
        with self._lock:
            self._buffer.append(line)
            if len(self._buffer) >= self.flush_every:
                self._flush_locked()

    def _flush_locked(self) -> None:
        if not self._buffer:
            return
        with self.path.open("a", encoding="utf-8") as handle:
            handle.writelines(self._buffer)
            handle.flush()
        self.written += len(self._buffer)
        self._buffer.clear()
        self.flushes += 1

    def flush(self) -> int:
        with self._lock:
            count = len(self._buffer)
            self._flush_locked()
            return count

    def close(self) -> None:
        self.flush()

    def __enter__(self) -> "JsonlWriter":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def stats(self) -> Dict[str, int]:
        return {"written": self.written, "flushes": self.flushes,
                "pending": len(self._buffer)}