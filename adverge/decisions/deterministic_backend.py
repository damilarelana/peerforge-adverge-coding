"""Deterministic backend alias (Part 34).

A thin project-local name for the deterministic backend, with a stable rule
ordering independent of insertion order.
"""
from __future__ import annotations

from typing import Any, Dict

from adverge.decision.deterministic import DeterministicBackend


class AliasBackend(DeterministicBackend):
    name = "deterministic-local"

    def decide(self, question: Dict[str, Any]) -> Dict[str, Any]:
        ordered = sorted(self.rules, key=lambda row: (-int(row.get("priority", 0)),
                                                      str(row.get("id"))))
        self.rules = ordered
        return super().decide(question)
