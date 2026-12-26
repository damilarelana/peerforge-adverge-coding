"""Regeneration detection (Part 38).

Distinguishes a file that was edited in place from one that was regenerated:
the detector keeps the previous content hash and compares the new content's
shared-line ratio. A total rewrite of a large file is reported as regeneration,
which matters because a regenerated file skipped the review that edits get.
"""
from __future__ import annotations

import difflib
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from adverge.security.canonical import sha256_hex


@dataclass
class Change:
    path: str
    before_hash: str
    after_hash: str
    shared_ratio: float
    regeneration: bool
    added_lines: int
    removed_lines: int

    @property
    def unchanged(self) -> bool:
        return self.before_hash == self.after_hash

    def as_dict(self) -> Dict[str, Any]:
        return {"path": self.path, "before_hash": self.before_hash,
                "after_hash": self.after_hash,
                "shared_ratio": self.shared_ratio,
                "regeneration": self.regeneration,
                "added_lines": self.added_lines,
                "removed_lines": self.removed_lines,
                "unchanged": self.before_hash == self.after_hash}


def compare(path: str, before: str, after: str, *,
            threshold: float = 0.5) -> Change:
    if not 0.0 < threshold <= 1.0:
        raise ValueError("threshold must be in (0, 1]")
    if before == after:
        return Change(path, sha256_hex(before), sha256_hex(after), 1.0, False, 0, 0)
    before_lines = before.splitlines()
    after_lines = after.splitlines()
    ratio = round(difflib.SequenceMatcher(None, before_lines, after_lines).ratio(), 4)
    added = removed = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(
            None, before_lines, after_lines).get_opcodes():
        if tag in ("replace", "delete"):
            removed += i2 - i1
        if tag in ("replace", "insert"):
            added += j2 - j1
    return Change(path, sha256_hex(before), sha256_hex(after), ratio,
                  ratio < threshold, added, removed)


def is_regeneration(history: List[str], *, threshold: float = 0.5) -> bool:
    """True when the latest rewrite shares little with the previous content."""
    if len(history) < 2:
        return False
    ratio = difflib.SequenceMatcher(None, history[-2].splitlines(),
                                    history[-1].splitlines()).ratio()
    return ratio < threshold
