"""Model profiles (Part 12.41, Part 125).

A profile is the facts a router needs: context window, cost per 1k tokens, and
capabilities. Unknown capability is absent, not assumed true; a profile missing
a required field is refused at registration.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional


@dataclass(frozen=True)
class Profile:
    name: str
    context_window: int
    cost_in_per_1k: float
    cost_out_per_1k: float
    capabilities: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("name is required")
        if self.context_window < 1:
            raise ValueError("context_window must be >= 1")
        if self.cost_in_per_1k < 0 or self.cost_out_per_1k < 0:
            raise ValueError("cost must be non-negative")

    def supports(self, capability: str) -> bool:
        return capability.lower() in {value.lower() for value in self.capabilities}

    def cost(self, input_tokens: int, output_tokens: int) -> float:
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("tokens must be non-negative")
        return round(input_tokens / 1000.0 * self.cost_in_per_1k
                     + output_tokens / 1000.0 * self.cost_out_per_1k, 8)

    def as_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "context_window": self.context_window,
                "cost_in_per_1k": self.cost_in_per_1k,
                "cost_out_per_1k": self.cost_out_per_1k,
                "capabilities": list(self.capabilities)}


class ProfileRegistry:
    def __init__(self) -> None:
        self._profiles: Dict[str, Profile] = {}

    def add(self, profile: Profile) -> Profile:
        if profile.name in self._profiles:
            raise ValueError("profile already registered: %s" % profile.name)
        self._profiles[profile.name] = profile
        return profile

    def get(self, name: str) -> Profile:
        if name not in self._profiles:
            raise KeyError("unknown profile: %s" % name)
        return self._profiles[name]

    def choose(self, *, context_tokens: int, capability: Optional[str] = None,
               max_cost_per_1k: Optional[float] = None) -> Optional[Profile]:
        candidates = [profile for profile in self._profiles.values()
                      if profile.context_window >= context_tokens
                      and (capability is None or profile.supports(capability))
                      and (max_cost_per_1k is None
                           or profile.cost_in_per_1k <= max_cost_per_1k)]
        if not candidates:
            return None
        return sorted(candidates, key=lambda profile: (
            profile.cost_in_per_1k + profile.cost_out_per_1k,
            -profile.context_window, profile.name))[0]

    def rows(self) -> List[Dict[str, Any]]:
        return [profile.as_dict() for profile in
                sorted(self._profiles.values(), key=lambda profile: profile.name)]
