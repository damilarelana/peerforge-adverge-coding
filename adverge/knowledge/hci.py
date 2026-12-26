"""Human confirmation gate (Part 43).

A human action needs an explicit confirmation token and an actor. Without them
the action is refused and the refusal names what is missing.
"""
from __future__ import annotations

from typing import Any, Dict


def confirm(*, actor: str, token: str, expected: str) -> Dict[str, Any]:
    if not actor.strip() or not token.strip():
        return {"confirmed": False, "reason": "actor and token are required"}
    if token != expected:
        return {"confirmed": False, "reason": "confirmation token mismatch"}
    return {"confirmed": True, "actor": actor}
