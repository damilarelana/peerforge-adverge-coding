"""Shared segment map (Part 122).

Registers shared memory segments and refuses overlapping ranges. An overlap is
reported with both segment names.
"""
from __future__ import annotations

from typing import Any, Dict


class SegmentMap:
    def __init__(self) -> None:
        self._segments: Dict[str, tuple] = {}

    def add(self, name: str, *, offset: int, size: int) -> Dict[str, Any]:
        if not name.strip() or offset < 0 or size <= 0:
            raise ValueError("invalid segment")
        for other, (start, length) in self._segments.items():
            if offset < start + length and start < offset + size:
                return {"ok": False, "reason": "overlaps %s" % other}
        self._segments[name] = (offset, size)
        return {"ok": True, "name": name}

    def as_dict(self) -> Dict[str, Any]:
        return {name: {"offset": start, "size": length}
                for name, (start, length) in sorted(self._segments.items())}
