"""Subagent registry (Part 31, Part 133).

Registers the available subagents with their capabilities and concurrency
limits. An unknown capability is absent, not permissive, and a lease cannot
exceed the declared limit.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Subagent:
    name: str
    capabilities: List[str] = field(default_factory=list)
    max_concurrency: int = 1
    cost_class: str = "standard"
    enabled: bool = True

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("name is required")
        if self.max_concurrency < 1:
            raise ValueError("max_concurrency must be >= 1")
        if self.cost_class not in ("cheap", "standard", "expensive"):
            raise ValueError("unknown cost_class: %s" % self.cost_class)

    def supports(self, capability: str) -> bool:
        return capability.lower() in {value.lower() for value in self.capabilities}

    def as_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "capabilities": list(self.capabilities),
                "max_concurrency": self.max_concurrency,
                "cost_class": self.cost_class, "enabled": self.enabled}


class SubagentRegistry:
    def __init__(self) -> None:
        self._agents: Dict[str, Subagent] = {}
        self._leases: Dict[str, int] = {}

    def register(self, agent: Subagent) -> Subagent:
        if agent.name in self._agents:
            raise ValueError("subagent already registered: %s" % agent.name)
        self._agents[agent.name] = agent
        self._leases[agent.name] = 0
        return agent

    def for_capability(self, capability: str) -> List[Subagent]:
        return sorted((agent for agent in self._agents.values()
                       if agent.enabled and agent.supports(capability)),
                      key=lambda agent: (agent.cost_class != "cheap", agent.name))

    def acquire(self, name: str) -> bool:
        agent = self._agents.get(name)
        if agent is None:
            raise KeyError("unknown subagent: %s" % name)
        if not agent.enabled:
            return False
        if self._leases[name] >= agent.max_concurrency:
            return False
        self._leases[name] += 1
        return True

    def release(self, name: str) -> bool:
        if self._leases.get(name, 0) <= 0:
            return False
        self._leases[name] -= 1
        return True

    def stats(self) -> Dict[str, Any]:
        return {"agents": len(self._agents),
                "leases": {name: count for name, count in sorted(self._leases.items())
                           if count},
                "enabled": sorted(name for name, agent in self._agents.items()
                                  if agent.enabled)}
