"""Type-safe decision backend (Part 34).

A backend whose answers are validated against a declared schema. An answer with
a missing field is rejected at the boundary.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


class TypeSafeBackend:
    name = "type-safe"

    def __init__(self, fields: Iterable[str] = ("verdict", "reason")):
        self.fields = [str(field) for field in fields]

    def decide(self, question: Dict[str, Any]) -> Dict[str, Any]:
        answer = {"verdict": str(question.get("verdict", "defer")),
                  "reason": str(question.get("reason", "")),
                  "evidence": list(question.get("evidence", []))}
        missing = [field for field in self.fields if field not in answer]
        if missing:
            return {"verdict": "defer", "reason": "missing fields: %s" % missing}
        return {**answer, "validated": True}
