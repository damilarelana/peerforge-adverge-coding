"""Thought stream (Part 73).

An append-only stream of thoughts with a monotonic index. A thought with no text
is refused, and the stream never rewrites earlier entries.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class Thought:
    index: int
    text: str

    def __post_init__(self) -> None:
        if self.index < 1:
            raise ValueError("index must be >= 1")
        if not self.text.strip():
            raise ValueError("thought text is required")


class ThoughtStream:
    def __init__(self) -> None:
        self._rows: List[Thought] = []

    def append(self, text: str) -> Thought:
        thought = Thought(len(self._rows) + 1, text)
        self._rows.append(thought)
        return thought

    def replay(self) -> List[Dict[str, Any]]:
        return [{"index": row.index, "text": row.text} for row in self._rows]
