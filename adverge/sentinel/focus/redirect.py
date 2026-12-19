"""Redirect messages (Part 325).

A redirect restates the goal and names the missing terms. It does not invent a
new plan, and it does not scold: the message is the anchor plus the gap.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List

MAX_TERMS = 8


def build(goal: str, missing: Iterable[str], *,
          level: str = "redirect") -> Dict[str, Any]:
    terms: List[str] = sorted({str(term) for term in missing if str(term).strip()})[:MAX_TERMS]
    if level not in ("nudge", "redirect", "pause"):
        raise ValueError("unsupported level: %s" % level)
    if level == "pause":
        message = ("Pause: the run has drifted from the goal. "
                   "Restate the goal before continuing: %s" % goal.strip())
    elif level == "nudge":
        message = "Reminder: the current goal is: %s" % goal.strip()
    else:
        message = ("Return to the goal: %s. "
                   "Still missing from the recent work: %s."
                   % (goal.strip(), ", ".join(terms) if terms else "(none)"))
    return {"level": level, "message": message, "missing_terms": terms,
            "goal": goal.strip()}


def is_safe(message: str) -> bool:
    """A redirect may not contain instructions to run commands or fetch URLs."""
    lowered = (message or "").lower()
    forbidden = ("curl ", "rm -rf", "http://", "https://", "eval(", "exec(")
    return not any(token in lowered for token in forbidden)