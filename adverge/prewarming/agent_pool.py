"""Agent pool prewarming (Part 133).

Prepares agents up to a target and reports how many are ready. Readiness requires
an explicit warm flag; nothing is assumed warm.
"""
from __future__ import annotations

from typing import Any, Dict, List


class WarmPool:
    def __init__(self, *, target: int) -> None:
        if target < 0:
            raise ValueError("target must be non-negative")
        self.target = target
        self.ready: List[str] = []

    def warm(self, agent: str) -> Dict[str, Any]:
        if not agent.strip():
            raise ValueError("agent is required")
        if agent in self.ready:
            return {"ok": True, "reason": "already warm", "ready": len(self.ready)}
        if len(self.ready) >= self.target:
            return {"ok": False, "reason": "target reached", "ready": len(self.ready)}
        self.ready.append(agent)
        return {"ok": True, "ready": len(self.ready), "complete": len(self.ready) >= self.target}
