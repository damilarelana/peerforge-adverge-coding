"""Cross-task evidence (Part 43).

Only evidence tied to the same task may support a task claim. This module
partitions evidence by task and refuses to borrow support from another task.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping


def for_task(task_id: str, evidence: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    if not str(task_id).strip():
        raise ValueError("task_id is required")
    own, borrowed = [], []
    for row in evidence:
        (own if str(row.get("task_id")) == str(task_id) else borrowed).append(dict(row))
    return {"task_id": str(task_id), "own": own, "borrowed": borrowed,
            "supported": bool(own),
            "borrowed_count": len(borrowed)}
