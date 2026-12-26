"""Code actions (Part 33).

A code action pairs code with its expected effect. An action with neither an
effect nor a test is refused: it cannot be judged.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class CodeAct:
    code: str
    expected_effect: str = ""
    test: str = ""

    def __post_init__(self) -> None:
        if not self.code.strip():
            raise ValueError("code is required")
        if not self.expected_effect.strip() and not self.test.strip():
            raise ValueError("an action needs an expected effect or a test")

    def as_dict(self) -> Dict[str, Any]:
        return {"code": self.code, "expected_effect": self.expected_effect,
                "test": self.test}
