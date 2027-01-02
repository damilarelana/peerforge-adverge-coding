"""Agent pool guard (Part 31, Part 133).

Caps how many agents of each role may run at once. A request beyond the cap is
refused with the role and its limit; it is not queued invisibly.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict


@dataclass
class PoolGuard:
    limits: Dict[str, int] = field(default_factory=dict)
    _active: Dict[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if any(limit < 1 for limit in self.limits.values()):
            raise ValueError("limits must be >= 1")

    def acquire(self, role: str) -> Dict[str, Any]:
        if role not in self.limits:
            return {"ok": False, "reason": "role has no limit: %s" % role}
        if self._active.get(role, 0) >= self.limits[role]:
            return {"ok": False, "reason": "role at capacity: %s" % role,
                    "limit": self.limits[role]}
        self._active[role] = self._active.get(role, 0) + 1
        return {"ok": True, "active": self._active[role]}

    def release(self, role: str) -> bool:
        if self._active.get(role, 0) <= 0:
            return False
        self._active[role] -= 1
        return True

    def snapshot(self) -> Dict[str, Any]:
        return {"limits": dict(sorted(self.limits.items())),
                "active": dict(sorted(self._active.items()))}
