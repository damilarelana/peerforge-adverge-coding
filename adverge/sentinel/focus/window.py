"""Rolling focus window (Part 165).

Drift is measured over recent work, not the whole run: one good message does not
undo ten off-topic ones, and an old tangent does not haunt a recovered run.
"""
from __future__ import annotations

import re
from collections import deque
from typing import Any, Deque, Dict, Iterable, List, Set

STOPWORDS = {"the", "and", "for", "with", "that", "this", "from", "into",
             "then", "when", "will", "have", "your", "should", "which",
             "they", "them", "are", "was", "were", "been", "being", "not",
             "but", "you", "its", "write", "make", "add", "use", "using"}


def terms(text: str) -> Set[str]:
    words = re.findall(r"[a-z][a-z0-9_]{3,}", (text or "").lower())
    return {word for word in words if word not in STOPWORDS}


class TermWindow:
    def __init__(self, *, maxlen: int = 10):
        if maxlen < 1:
            raise ValueError("maxlen must be >= 1")
        self._items: Deque[Set[str]] = deque(maxlen=maxlen)

    def add(self, text: str) -> Set[str]:
        row = terms(text)
        self._items.append(row)
        return row

    def combined(self) -> Set[str]:
        union: Set[str] = set()
        for row in self._items:
            union |= row
        return union

    def overlap(self, anchor: Iterable[str]) -> float:
        target = set(anchor)
        if not target:
            return 0.0
        return round(len(target & self.combined()) / len(target), 4)

    def __len__(self) -> int:
        return len(self._items)

    def clear(self) -> None:
        self._items.clear()

    def as_dict(self) -> Dict[str, Any]:
        return {"messages": len(self._items),
                "terms": sorted(self.combined())}