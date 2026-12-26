"""Receipt writer (Part 125).

Writes a receipt with an idempotency key and a digest. A duplicate key with a
different digest is refused.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


class ReceiptWriter:
    def __init__(self, path: Path | str = "ledger/receipts.jsonl"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, key: str, *, digest: str, body: Dict[str, Any]) -> Dict[str, Any]:
        if not key.strip() or not digest.strip():
            raise ValueError("key and digest are required")
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                if row.get("key") == key:
                    if row.get("digest") != digest:
                        return {"ok": False, "reason": "key reused with a different digest"}
                    return {"ok": True, "replay": True, "receipt": row}
        row = {"key": key, "digest": digest, "body": body}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
        return {"ok": True, "replay": False, "receipt": row}
