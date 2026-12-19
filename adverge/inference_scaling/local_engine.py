"""Local inference engine (Part 215).

Reports the local engine's declared limits. A request beyond the context window
is refused with the limit; it is not silently truncated.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass(frozen=True)
class LocalEngine:
    context_window: int = 8192
    max_concurrency: int = 1

    def __post_init__(self) -> None:
        if self.context_window < 1 or self.max_concurrency < 1:
            raise ValueError("limits must be >= 1")

    def admit(self, tokens: int, *, concurrency: int = 1) -> Dict[str, Any]:
        if tokens < 0 or concurrency < 1:
            raise ValueError("tokens must be non-negative and concurrency >= 1")
        if tokens > self.context_window:
            return {"allowed": False, "reason": "context window exceeded",
                    "limit": self.context_window}
        if concurrency > self.max_concurrency:
            return {"allowed": False, "reason": "concurrency exceeded",
                    "limit": self.max_concurrency}
        return {"allowed": True, "context_window": self.context_window}
