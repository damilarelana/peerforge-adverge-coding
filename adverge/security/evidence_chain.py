"""Hash-chained evidence record (Parts 206, 275).

Evidence is append-only and ordered. The chain proves that no earlier entry was
edited after the fact; it does not prove the entry is true. ``verify`` reports
the first broken link and never repairs it.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from adverge import timeutil
from adverge.security.canonical import sha256_hex


class EvidenceError(RuntimeError):
    """A chain entry is missing, malformed, or out of order."""


class EvidenceChain:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, kind: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        entries = self.entries()
        prev = entries[-1]["hash"] if entries else "0" * 64
        entry = {
            "seq": len(entries),
            "ts": timeutil.iso(),
            "kind": kind,
            "payload": payload,
            "prev": prev,
        }
        entry["hash"] = sha256_hex(entry)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, sort_keys=True) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        return entry

    def entries(self) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        rows: List[Dict[str, Any]] = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
        return rows

    def verify(self) -> Dict[str, Any]:
        prev = "0" * 64
        for index, entry in enumerate(self.entries()):
            recorded = entry.get("hash")
            body = {key: value for key, value in entry.items() if key != "hash"}
            if entry.get("prev") != prev or sha256_hex(body) != recorded:
                return {"ok": False, "entries": index, "broken_at": index}
            prev = recorded
        return {"ok": True, "entries": len(self.entries()), "broken_at": None}