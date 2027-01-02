"""Null decision backend (Part 34).

Always defers and says why. It exists so an unconfigured deployment fails closed
instead of accepting by default.
"""
from __future__ import annotations

from typing import Any, Dict


class NullBackend:
    name = "null"

    def decide(self, question: Dict[str, Any]) -> Dict[str, Any]:
        return {"verdict": "defer", "rule": None,
                "reason": "no decision backend configured"}
