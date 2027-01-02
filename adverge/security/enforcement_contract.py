"""Enforcement contract (Part 283).

Declares the operations a host will allow and refuses anything not listed. The
contract has no implicit allow rule.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


class Contract:
    def __init__(self, allowed: Iterable[str] | None = None):
        self.allowed = {str(item) for item in (allowed or [])}

    def check(self, operation: str) -> Dict[str, Any]:
        if not operation.strip():
            return {"allowed": False, "reason": "empty operation"}
        if operation in self.allowed:
            return {"allowed": True, "operation": operation}
        return {"allowed": False, "reason": "not in the enforcement contract",
                "operation": operation}
