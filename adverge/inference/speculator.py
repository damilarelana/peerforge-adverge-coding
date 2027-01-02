"""Speculative decoding (Part 215).

Accepts speculative tokens only while they match the target; the first mismatch
truncates the draft. The accepted count is reported, not assumed.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


def accept(draft: Iterable[str], target: Iterable[str]) -> Dict[str, Any]:
    draft_rows, target_rows = list(draft), list(target)
    accepted: List[str] = []
    for index, token in enumerate(draft_rows):
        if index >= len(target_rows) or token != target_rows[index]:
            break
        accepted.append(token)
    return {"accepted": accepted, "count": len(accepted),
            "draft": len(draft_rows), "truncated": len(accepted) < len(draft_rows)}
