"""ReRoute log (Part 333): append-only decisions, no rewriting."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from adverge import timeutil


class RerouteLog:
    def __init__(self, path: Path | str = "ledger/reroute.jsonl"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, record: Dict[str, Any]) -> Dict[str, Any]:
        entry = {"ts": timeutil.iso(), **record}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, sort_keys=True) + "\n")
        return entry

    def entries(self) -> List[Dict[str, Any]]:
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
        return self.entries()[-limit:]