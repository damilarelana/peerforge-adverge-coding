"""Transfer discipline (Part 123, Part 119).

Preflights a transfer against per-call and cumulative byte limits before any
bytes move. Exceeding a limit returns a refusal with the numbers; it does not
send a truncated payload and call it success.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class TransferBudget:
    per_call_bytes: int
    total_bytes: int
    used_bytes: int = 0

    def __post_init__(self) -> None:
        if self.per_call_bytes <= 0 or self.total_bytes <= 0:
            raise ValueError("limits must be positive")
        if self.per_call_bytes > self.total_bytes:
            raise ValueError("per-call limit cannot exceed the total")
        if self.used_bytes < 0 or self.used_bytes > self.total_bytes:
            raise ValueError("used_bytes out of range")

    def check(self, size_bytes: int) -> Dict[str, Any]:
        if size_bytes < 0:
            raise ValueError("size must be non-negative")
        if size_bytes > self.per_call_bytes:
            return {"allowed": False, "reason": "exceeds per-call limit",
                    "size": size_bytes, "limit": self.per_call_bytes}
        if self.used_bytes + size_bytes > self.total_bytes:
            return {"allowed": False, "reason": "exceeds total budget",
                    "remaining": self.total_bytes - self.used_bytes,
                    "size": size_bytes}
        return {"allowed": True, "remaining": self.total_bytes - self.used_bytes - size_bytes}

    def commit(self, size_bytes: int) -> Dict[str, Any]:
        verdict = self.check(size_bytes)
        if verdict["allowed"]:
            self.used_bytes += size_bytes
            verdict["used"] = self.used_bytes
        return verdict
