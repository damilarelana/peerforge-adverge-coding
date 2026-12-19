"""Prompt registry (Part 45).

Registers named prompts with versions and refuses duplicates. A lookup for an
unknown name raises; it never returns an empty prompt.
"""
from __future__ import annotations

from typing import Any, Dict


class PromptRegistry:
    def __init__(self) -> None:
        self._rows: Dict[str, Dict[str, Any]] = {}

    def add(self, name: str, text: str, *, version: int = 1) -> None:
        if not name.strip() or not text.strip():
            raise ValueError("name and text are required")
        if name in self._rows:
            raise ValueError("prompt already registered: %s" % name)
        self._rows[name] = {"text": text, "version": int(version)}

    def get(self, name: str) -> Dict[str, Any]:
        row = self._rows.get(name)
        if row is None:
            raise KeyError("unknown prompt: %s" % name)
        return dict(row)
