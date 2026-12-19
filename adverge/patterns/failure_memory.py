"""Failure memory (Part 49).

Stores failure patterns with the fix that worked. A repeat of a known signature
returns the recorded fix; an unknown one is added with `fix=None`, not invented.
"""
from __future__ import annotations

from typing import Any, Dict, List


class FailureMemory:
    def __init__(self) -> None:
        self._rows: Dict[str, Dict[str, Any]] = {}

    def record(self, signature: str, *, fix: str = "", evidence: str = "") -> Dict[str, Any]:
        if not signature.strip():
            raise ValueError("signature is required")
        row = self._rows.setdefault(signature, {"signature": signature,
                                                "fix": "", "count": 0,
                                                "evidence": []})
        row["count"] += 1
        if fix:
            row["fix"] = fix
        if evidence:
            row["evidence"].append(evidence)
        return dict(row)

    def lookup(self, signature: str) -> Dict[str, Any]:
        row = self._rows.get(signature)
        if row is None:
            return {"known": False, "fix": None, "count": 0}
        return {"known": True, "fix": row["fix"], "count": row["count"]}

    def summary(self) -> Dict[str, Any]:
        return {"signatures": len(self._rows),
                "with_fix": sum(1 for row in self._rows.values() if row["fix"])}
