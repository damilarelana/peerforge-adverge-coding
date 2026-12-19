"""Reroute actions (Part 33).

Chooses a concrete reroute action from a failure category: retry, alternate,
escalate. An unknown category escalates; it never retries blindly.
"""
from __future__ import annotations

from typing import Any, Dict

ACTIONS = {"timeout": "retry", "rate_limit": "retry", "network": "alternate",
           "parse": "fix", "assertion": "fix", "permission": "escalate"}


def choose(category: str) -> Dict[str, Any]:
    action = ACTIONS.get(category)
    if action is None:
        return {"action": "escalate", "known": False,
                "reason": "unknown category: %s" % category}
    return {"action": action, "known": True}
