"""Compaction guard (Part 245, Part 12.41 CONST-3).

Compaction may shorten prose; it may not drop identifiers that a later stage
needs. The guard compares the compressed text against a required-token set and
refuses a compaction that loses one. It also reports how much was removed, so
"compressed" is a measurement rather than a claim.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List

DEFAULT_MAX_REMOVAL = 0.9


@dataclass
class CompactionCheck:
    ok: bool
    kept: int
    missing: List[str]
    removal_ratio: float
    note: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {"ok": self.ok, "kept": self.kept, "missing": self.missing,
                "removal_ratio": self.removal_ratio, "note": self.note}


def check(before: str, after: str, required: Iterable[str], *,
          max_removal: float = DEFAULT_MAX_REMOVAL) -> CompactionCheck:
    tokens = [str(token) for token in required if str(token).strip()]
    missing = [token for token in tokens if token not in (after or "")]
    before_len = len(before or "")
    after_len = len(after or "")
    removal = round(1.0 - (after_len / before_len), 4) if before_len else 0.0
    too_much = removal > float(max_removal)
    note = ""
    if too_much:
        note = "removed %.0f%% of the text (limit %.0f%%)" % (
            removal * 100, float(max_removal) * 100)
    return CompactionCheck(not missing and not too_much,
                           len(tokens) - len(missing), missing, removal, note)


def assert_preserved(before: str, after: str, required: Iterable[str], *,
                     max_removal: float = DEFAULT_MAX_REMOVAL) -> CompactionCheck:
    result = check(before, after, required, max_removal=max_removal)
    if not result.ok:
        raise ValueError("compaction lost %s%s"
                         % (", ".join(result.missing) or "text",
                            ("; " + result.note) if result.note else ""))
    return result
