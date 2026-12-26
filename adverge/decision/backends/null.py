"""Null backend (Part 34).

Always defers and names itself. A deployment without a backend fails closed.
"""
from __future__ import annotations

from typing import Any, Dict


class NullBackend:
    name = "null"

    def decide(self, question: Dict[str, Any]) -> Dict[str, Any]:
        return {"verdict": "defer", "reason": "no backend configured",
                "backend": self.name, "question": question.get("id")}
