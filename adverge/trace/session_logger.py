"""Session logger (Part 66).

One append-only file per task, one JSON object per line, sequence numbers that
continue after a restart. A torn tail is ignored on read; it is never rewritten.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from adverge import timeutil


class SessionLogger:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _next_seq(self) -> int:
        seq = 0
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    try:
                        seq = max(seq, int(json.loads(line).get("seq", 0)))
                    except (ValueError, TypeError):
                        continue
        return seq + 1

    def append(self, kind: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        event = {"seq": self._next_seq(), "ts": timeutil.iso(),
                 "kind": kind, "payload": dict(payload or {})}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, sort_keys=True) + "\n")
            handle.flush()
        return event

    def events(self) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        rows = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
        return rows

    def tail(self, limit: int = 20) -> List[Dict[str, Any]]:
        return self.events()[-max(1, int(limit)):]

    def count(self) -> int:
        return len(self.events())