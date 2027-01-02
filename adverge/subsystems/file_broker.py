"""File broker — actuator as recorder (Part 214, Part 263).

Every write goes through the broker, and every write records the hash before and
after. The record is the evidence that a file changed and who changed it; a file
whose current hash is not the recorded hash was changed outside the broker.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from adverge import timeutil
from adverge.security.canonical import sha256_hex
from adverge.security.host_enforcement import resolve_within


class BrokerError(PermissionError):
    """A path escaped the root, or a write was not recorded."""


class FileBroker:
    def __init__(self, root: Path | str, *,
                 ledger: Path | str = "ledger/file_broker.jsonl"):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.ledger = Path(ledger)

    def _resolve(self, path: Path | str) -> Path:
        candidate = Path(path)
        if not candidate.is_absolute():
            candidate = self.root / candidate
        try:
            return resolve_within(candidate, [self.root])
        except PermissionError as exc:
            raise BrokerError(str(exc)) from exc

    def read(self, path: Path | str) -> Dict[str, Any]:
        target = self._resolve(path)
        try:
            data = target.read_bytes()
        except OSError as exc:
            return {"path": str(target), "outcome": "UNREADABLE",
                    "error": str(exc), "bytes": 0, "sha256": None}
        return {"path": str(target),
                "outcome": "SUCCESS_WITH_DATA" if data else "SUCCESS_EMPTY",
                "bytes": len(data), "sha256": sha256_hex(data)}

    def write(self, path: Path | str, content: bytes | str, *,
              actor: str = "") -> Dict[str, Any]:
        target = self._resolve(path)
        before = None
        if target.exists():
            before = sha256_hex(target.read_bytes())
        data = content.encode("utf-8") if isinstance(content, str) else bytes(content)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        after = sha256_hex(data)
        record = {"ts": timeutil.iso(), "path": str(target), "actor": actor,
                  "before": before, "after": after, "bytes": len(data)}
        self.ledger.parent.mkdir(parents=True, exist_ok=True)
        with self.ledger.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
        return record

    def history(self, path: Path | str) -> List[Dict[str, Any]]:
        target = str(self._resolve(path))
        if not self.ledger.exists():
            return []
        rows = []
        for line in self.ledger.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("path") == target:
                    rows.append(row)
        return rows

    def verify(self, path: Path | str) -> Dict[str, Any]:
        target = self._resolve(path)
        rows = self.history(target)
        if not target.exists():
            return {"ok": False, "reason": "file missing", "path": str(target)}
        if not rows:
            return {"ok": False, "reason": "no recorded write", "path": str(target)}
        current = sha256_hex(target.read_bytes())
        expected = rows[-1]["after"]
        return {"ok": current == expected, "path": str(target),
                "expected": expected, "current": current}