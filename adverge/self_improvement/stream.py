"""Improvement stream (Part 39).

An append-only stream of improvement events. Replaying returns events in order;
a malformed line is counted and skipped, never treated as an event.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


class Stream:
    def __init__(self, path: Path | str = "ledger/improvement_stream.jsonl"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, event: Dict[str, Any]) -> Dict[str, Any]:
        if "kind" not in event:
            raise ValueError("an event needs a kind")
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, sort_keys=True) + "\n")
        return event

    def replay(self) -> Dict[str, Any]:
        if not self.path.exists():
            return {"events": [], "malformed": 0}
        rows, malformed = [], 0
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except ValueError:
                malformed += 1
        return {"events": rows, "malformed": malformed}
