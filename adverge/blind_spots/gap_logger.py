"""Gap logging (Part 202).

Logs gap observations as JSONL with a count per id. A missing evidence field is
recorded as empty and marked unverified.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


class GapLogger:
    def __init__(self, path: Path | str = "ledger/blind_spots/gaps.jsonl"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, gap_id: str, *, kind: str, evidence: str = "") -> Dict[str, Any]:
        if not gap_id.strip() or not kind.strip():
            raise ValueError("gap_id and kind are required")
        row = {"id": gap_id, "kind": kind, "evidence": evidence,
               "verified": bool(evidence.strip())}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
        return row

    def counts(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    try:
                        counts[json.loads(line)["id"]] = counts.get(
                            json.loads(line)["id"], 0) + 1
                    except (ValueError, KeyError):
                        continue
        return dict(sorted(counts.items()))
