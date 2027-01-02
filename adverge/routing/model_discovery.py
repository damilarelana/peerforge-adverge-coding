"""Model discovery cache (Part 125).

Holds discovered provider models with a timestamp and refuses to serve an entry
older than its TTL. An empty discovery result is cached as empty, so the caller
does not re-crawl on every request.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Discovery:
    ttl_seconds: float = 300.0
    entries: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.ttl_seconds <= 0:
            raise ValueError("ttl must be positive")

    def store(self, provider: str, models: List[str], *, now: float) -> Dict[str, Any]:
        if not provider.strip():
            raise ValueError("provider is required")
        self.entries[provider] = {"models": sorted({str(m) for m in models}),
                                  "at": float(now)}
        return self.entries[provider]

    def get(self, provider: str, *, now: float) -> Optional[Dict[str, Any]]:
        row = self.entries.get(provider)
        if row is None:
            return None
        if now - row["at"] > self.ttl_seconds:
            del self.entries[provider]
            return None
        return dict(row)
