"""Decision routing (Part 34).

Chooses a backend by name and fails closed to the null backend when the name is
unknown. The response says which backend answered.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable

from adverge.decision.null import NullBackend


class DecisionRouter:
    def __init__(self, backends: Iterable[Any] = ()):
        self._backends = {backend.name: backend for backend in backends}
        self._null = NullBackend()

    def decide(self, backend: str, question: Dict[str, Any]) -> Dict[str, Any]:
        chosen = self._backends.get(backend, self._null)
        answer = dict(chosen.decide(question))
        answer["backend"] = chosen.name
        answer["requested"] = backend
        return answer

    def names(self) -> list:
        return sorted(self._backends)
