"""Read-only ledger queries used by the service and CLI (Part 45)."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from adverge.ledger import read_entries
from adverge.ledger.reducer import reduce_events


class LedgerQuery:
    def __init__(self, root: Optional[Path] = None):
        self.root = Path(root) if root else None

    def task(self, task_id: str, kind: str = "stage") -> List[Dict[str, Any]]:
        return read_entries(kind, task_id, root=self.root)

    def failures(self, limit: int = 10) -> List[Dict[str, Any]]:
        rows = read_entries("agent_failure", "", root=self.root)
        return rows[-limit:]

    def summary(self) -> Dict[str, Any]:
        from adverge.ledger import iter_entries
        return reduce_events(iter_entries(self.root))

    def cost(self, task_id: str) -> float:
        total = 0.0
        for entry in self.task(task_id):
            payload = entry.get("payload") or {}
            if isinstance(payload.get("cost_usd"), (int, float)):
                total += float(payload["cost_usd"])
        return round(total, 6)