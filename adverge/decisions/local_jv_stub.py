"""Local JV stub (Part 34).

A deliberately explicit placeholder: it always defers and names itself. It is
not a silent no-op, and it cannot be mistaken for a real decision.
"""
from __future__ import annotations

from typing import Any, Dict

NAME = "local-jv-stub"


def decide(question: Dict[str, Any]) -> Dict[str, Any]:
    return {"verdict": "defer", "reason": "local JV is not implemented",
            "backend": NAME, "question": question.get("id")}
