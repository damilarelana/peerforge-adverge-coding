"""Checkpoint ledger (Part 72).

An append-only list of checkpoint receipts. A duplicate id is refused, so a
resume point cannot be silently overwritten.
"""
from __future__ import annotations

from typing import Any, Dict, List


class CheckpointLedger:
    def __init__(self) -> None:
        self._rows: List[Dict[str, Any]] = []

    def append(self, checkpoint_id: str, *, ts: str, digest: str) -> Dict[str, Any]:
        if not checkpoint_id.strip() or not ts.strip() or not digest.strip():
            raise ValueError("id, ts, and digest are required")
        if any(row["id"] == checkpoint_id for row in self._rows):
            raise ValueError("checkpoint already recorded: %s" % checkpoint_id)
        row = {"id": checkpoint_id, "ts": ts, "digest": digest}
        self._rows.append(row)
        return row

    def latest(self) -> Dict[str, Any] | None:
        return self._rows[-1] if self._rows else None

    def count(self) -> int:
        return len(self._rows)
