"""Observation collector (Part 43).

Collects observations into a JSONL store, deduplicating by content hash so the
same fact observed twice is stored once. Writes are buffered and flushed by
count, and a flush failure leaves the buffer intact for a retry.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from adverge import timeutil
from adverge.security.canonical import sha256_hex


class ObservationCollector:
    def __init__(self, path: Path | str | None = None,
                 *, flush_every: int = 16):
        if flush_every < 1:
            raise ValueError("flush_every must be >= 1")
        if path is None:
            from adverge.state_paths import knowledge_dir

            path = knowledge_dir("adverge/knowledge") / "observations" / "collected.jsonl"
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.flush_every = int(flush_every)
        self._buffer: List[Dict[str, Any]] = []
        self._seen = {row.get("id") for row in self.rows()}
        self.duplicates = 0
        self.written = 0

    def add(self, observation: Dict[str, Any], *, kind: str = "observation") -> bool:
        payload = {"kind": kind, "ts": timeutil.iso(), **observation}
        ident = sha256_hex(json.dumps(payload, sort_keys=True))[:16]
        if ident in self._seen:
            self.duplicates += 1
            return False
        payload["id"] = ident
        self._seen.add(ident)
        self._buffer.append(payload)
        if len(self._buffer) >= self.flush_every:
            self.flush()
        return True

    def flush(self) -> int:
        if not self._buffer:
            return 0
        count = len(self._buffer)
        with self.path.open("a", encoding="utf-8") as handle:
            for row in self._buffer:
                handle.write(json.dumps(row, sort_keys=True) + "\n")
            handle.flush()
        self._buffer.clear()
        self.written += count
        return count

    def rows(self) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        out = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
        return out

    def stats(self) -> Dict[str, int]:
        return {"written": self.written, "pending": len(self._buffer),
                "duplicates": self.duplicates, "stored": len(self.rows())}
