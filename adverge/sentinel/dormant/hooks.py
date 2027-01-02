"""Dormant-pool hook adapter (Part 329, INV-4674).

The only writer path the park step needs. Entries are appended to
``<task_dir>/dormant/pool.jsonl`` with the fields a later reader needs, and the
hook fails open: any error returns False and never blocks agent selection.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List


@dataclass
class DormantEntry:
    path_id: str
    task_id: str
    agent_id: str
    event_index: int
    reason: str
    origin: str = "forkflush_nonwinner"
    snapshot: str = ""
    category: str = ""
    evidence: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)


def prune_to_dormant(*, task_id: str, task_dir: Path, agent_id: str,
                     event_index: int, branch_text: str,
                     branch_content_path: str, task_category: str,
                     plan_anchor_keywords: frozenset,
                     dormant_reason: str,
                     decision_chain: list) -> bool:
    try:
        entry = DormantEntry(
            path_id="%s:%s:%s:%s" % (task_id, agent_id, event_index, dormant_reason),
            task_id=str(task_id), agent_id=str(agent_id),
            event_index=int(event_index), reason=str(dormant_reason),
            snapshot=(branch_text or "")[:500], category=str(task_category),
            evidence=[str(item) for item in (decision_chain or [])][:20])
        folder = Path(task_dir) / "dormant"
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / "pool.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry.as_dict(), sort_keys=True) + "\n")
        return True
    except Exception:
        return False
