"""Tiered memory manager (Part 37, Part 72).

Working memory is bounded and FIFO; an item accessed repeatedly is promoted to
episodic memory before it is evicted, so hot facts survive a small working set.
A promotion is recorded with its access count.
"""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

PROMOTE_AT = 3


@dataclass
class MemoryManager:
    working_capacity: int = 16
    episodic_capacity: int = 256
    promote_at: int = PROMOTE_AT
    _working: "OrderedDict[str, Any]" = field(default_factory=OrderedDict)
    _access: Dict[str, int] = field(default_factory=dict)
    _episodic: Dict[str, Any] = field(default_factory=dict)
    promotions: int = 0

    def __post_init__(self) -> None:
        if self.working_capacity < 1 or self.episodic_capacity < 1:
            raise ValueError("capacities must be >= 1")
        if self.promote_at < 1:
            raise ValueError("promote_at must be >= 1")

    def put(self, key: str, value: Any) -> None:
        if key in self._working:
            self._working.move_to_end(key)
        self._working[key] = value
        while len(self._working) > self.working_capacity:
            evicted, value = self._working.popitem(last=False)
            if self._access.get(evicted, 0) >= self.promote_at:
                self._promote(evicted, value)

    def get(self, key: str, default: Any = None) -> Any:
        if key in self._working:
            self._access[key] = self._access.get(key, 0) + 1
            self._working.move_to_end(key)
            return self._working[key]
        return self._episodic.get(key, default)

    def _promote(self, key: str, value: Any) -> None:
        if key in self._episodic:
            return
        if len(self._episodic) >= self.episodic_capacity:
            self._episodic.pop(next(iter(self._episodic)))
        self._episodic[key] = value
        self.promotions += 1

    def stats(self) -> Dict[str, Any]:
        return {"working": len(self._working), "episodic": len(self._episodic),
                "promotions": self.promotions, "capacity": self.working_capacity}
