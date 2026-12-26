"""ReRoute replay (Part 333): deterministic fold of the decision log.

Replay answers one question: what state would the engine be in, given these
entries in this order? It does not re-evaluate policies against new metrics.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List

from adverge.reroute.engine import Action


def replay(entries: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    actions: List[Dict[str, Any]] = []
    fired: Dict[str, bool] = {}
    last: Dict[str, Any] = {}
    for entry in entries:
        if entry.get("kind") != "action":
            continue
        actions.append(entry)
        policy = str(entry.get("policy", ""))
        if policy:
            fired[policy] = True
            last[policy] = entry.get("ts")
    return {"actions": len(actions), "policies": sorted(fired),
            "fired": fired, "last_fired": last,
            "by_action": _count(actions, "action")}


def _count(rows: List[Dict[str, Any]], key: str) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for row in rows:
        value = str(row.get(key, "unknown"))
        counts[value] = counts.get(value, 0) + 1
    return dict(sorted(counts.items()))


def actions_from(entries: Iterable[Dict[str, Any]]) -> List[Action]:
    out = []
    for entry in entries:
        if entry.get("kind") != "action":
            continue
        out.append(Action(policy=str(entry.get("policy", "")),
                          action=str(entry.get("action", "")),
                          metric=str(entry.get("metric", "")),
                          value=float(entry.get("value", 0.0)),
                          threshold=float(entry.get("threshold", 0.0)),
                          severity=str(entry.get("severity", "warning")),
                          escalate_to=str(entry.get("escalate_to", "")),
                          reason=str(entry.get("reason", ""))))
    return out