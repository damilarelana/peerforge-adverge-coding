"""Verification skill creation (Part 45).

Creates a verification skill bound to a check command. A skill without a command
cannot verify anything and is refused.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class VerificationSkill:
    name: str
    command: str

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("name is required")
        if not self.command.strip():
            raise ValueError("a verification skill needs a command")

    def as_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "command": self.command}
