"""Arena allocator: bounded slot reuse (Part 122).

Reuses a fixed number of slots and refuses to exceed the pool size. Exhaustion is
reported as `None`, not as an unbounded allocation that hides the pressure.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Arena:
    capacity: int
    _free: List[Any] = field(default_factory=list)
    _in_use: int = 0
    acquisitions: int = 0
    exhaustions: int = 0

    def __post_init__(self) -> None:
        if self.capacity < 1:
            raise ValueError("capacity must be >= 1")

    def acquire(self) -> Optional[Any]:
        if self._in_use >= self.capacity:
            self.exhaustions += 1
            return None
        self._in_use += 1
        self.acquisitions += 1
        return self._free.pop() if self._free else {"slot": self._in_use}

    def release(self, item: Any) -> None:
        if self._in_use <= 0:
            raise ValueError("release without a matching acquire")
        self._in_use -= 1
        self._free.append(item)

    def stats(self) -> Dict[str, Any]:
        return {"capacity": self.capacity, "in_use": self._in_use,
                "free": len(self._free), "acquisitions": self.acquisitions,
                "exhaustions": self.exhaustions}
