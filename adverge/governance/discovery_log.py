"""Governance discovery log (Part 339).

Records discovery events with actor and evidence. An event without evidence is
refused: the log is an audit trail, not a notebook.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


class DiscoveryLog:
    def __init__(self, path: Path | str = "ledger/governance_discovery.jsonl"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, event: str, *, actor: str, evidence: str) -> Dict[str, Any]:
        if not event.strip() or not actor.strip() or not evidence.strip():
            raise ValueError("event, actor, and evidence are required")
        row = {"event": event, "actor": actor, "evidence": evidence}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
        return row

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
