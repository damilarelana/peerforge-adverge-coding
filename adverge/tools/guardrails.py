"""Tool guardrails (Part 33, Part 283).

Declares which tools may run without approval. An unlisted tool is denied; the
denial names the tool and says approval is required.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


class Guardrails:
    def __init__(self, *, allowed: Iterable[str] = (), require_approval: Iterable[str] = ()):
        self.allowed = {str(name) for name in allowed}
        self.require_approval = {str(name) for name in require_approval}
        overlap = self.allowed & self.require_approval
        if overlap:
            raise ValueError("tools in both sets: %s" % sorted(overlap))

    def check(self, tool: str) -> Dict[str, Any]:
        if tool in self.allowed:
            return {"allowed": True, "approval": False}
        if tool in self.require_approval:
            return {"allowed": False, "approval": True,
                    "reason": "approval required for %s" % tool}
        return {"allowed": False, "approval": False,
                "reason": "tool not allowed: %s" % tool}
