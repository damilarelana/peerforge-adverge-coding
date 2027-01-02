"""Decision backend facade (Part 34).

Wraps the router with normalisation so callers see one shape. The facade reports
the backend that answered and whether it was the requested one.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable

from adverge.decision.adapter import normalise
from adverge.decision.router import DecisionRouter


class BackendFacade:
    def __init__(self, backends: Iterable[Any] = ()):
        self.router = DecisionRouter(backends)

    def decide(self, name: str, question: Dict[str, Any]) -> Dict[str, Any]:
        raw = self.router.decide(name, question)
        answer = normalise(raw)
        answer["backend"] = raw.get("backend")
        answer["requested"] = raw.get("requested")
        answer["fallback"] = raw.get("backend") != raw.get("requested")
        return answer
