"""Ledger reducer — deterministic fold of the event ledger (Part 228).

The reducer is read-only: it never appends. Feeding the same entries in the
same order always produces the same state (REPRO-1).
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


def reduce_events(entries: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """Fold ledger entries into per-task state.

    Recognised payload shapes are additive; unknown payloads are counted, never
    interpreted. ``order`` is preserved so a replay can be compared byte-wise.
    """
    tasks: Dict[str, Dict[str, Any]] = {}
    kinds: Dict[str, int] = {}
    order: List[int] = []
    for entry in entries:
        kind = entry.get("kind", "unknown")
        kinds[kind] = kinds.get(kind, 0) + 1
        order.append(entry.get("seq", len(order)))
        task_id = entry.get("task_id") or "_global"
        state = tasks.setdefault(task_id, {
            "events": 0, "status": "unknown", "mode": None,
            "winner": None, "cost_usd": 0.0, "last_ts": None,
        })
        state["events"] += 1
        state["last_ts"] = entry.get("ts")
        payload = entry.get("payload") or {}
        if kind in ("stage", "event") and payload.get("status"):
            state["status"] = payload["status"]
        if payload.get("mode"):
            state["mode"] = payload["mode"]
        if payload.get("winner"):
            state["winner"] = payload["winner"]
        if isinstance(payload.get("cost_usd"), (int, float)):
            state["cost_usd"] = round(state["cost_usd"] + float(payload["cost_usd"]), 6)
    return {
        "tasks": tasks,
        "kinds": dict(sorted(kinds.items())),
        "entry_count": len(order),
        "seq_order": order,
    }


def summarize(tasks: Dict[str, Dict[str, Any]]) -> Dict[str, int]:
    """Count task states for a report header."""
    counts: Dict[str, int] = {}
    for state in tasks.values():
        counts[state["status"]] = counts.get(state["status"], 0) + 1
    return dict(sorted(counts.items()))