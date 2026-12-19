"""Concurrency governor (Part 232): one place that bounds parallel work.

Modes ask the governor for a slot; the governor enforces the deployment cap,
a per-run budget, and a hard ceiling on agent count. LIFO->FIFO pool tuning is
out of scope here: this is the admission decision, not a thread pool.
"""
from __future__ import annotations

import threading
from contextlib import contextmanager
from typing import Any, Dict, Iterator, Mapping

MAX_AGENTS = 4


class GovernorError(RuntimeError):
    """Admission refused: capacity or budget exhausted."""


class Governor:
    def __init__(self, max_concurrent: int = MAX_AGENTS,
                 budget: float | None = None):
        self.max_concurrent = max(1, int(max_concurrent))
        self.budget = float(budget) if budget is not None else None
        self._slots = threading.BoundedSemaphore(self.max_concurrent)
        self._lock = threading.Lock()
        self.spent = 0.0
        self.active = 0

    @classmethod
    def from_config(cls, config: Mapping[str, Any]) -> "Governor":
        deployment = config.get("deployment", {}) if isinstance(config, Mapping) else {}
        meta = config.get("meta", {}) if isinstance(config, Mapping) else {}
        return cls(max_concurrent=int(deployment.get("max_concurrent_agents", MAX_AGENTS)),
                   budget=float(meta.get("max_cost_per_run", 3.0)))

    @contextmanager
    def slot(self) -> Iterator["Governor"]:
        if self.budget is not None and self.spent > self.budget:
            raise GovernorError("budget exhausted (%.4f > %.4f)"
                                % (self.spent, self.budget))
        acquired = self._slots.acquire(timeout=30)
        if not acquired:
            raise GovernorError("no slot within 30s (max %d)" % self.max_concurrent)
        with self._lock:
            self.active += 1
        try:
            yield self
        finally:
            with self._lock:
                self.active -= 1
            self._slots.release()

    def charge(self, amount: float) -> None:
        with self._lock:
            self.spent = round(self.spent + max(0.0, float(amount)), 8)
            if self.budget is not None and self.spent > self.budget:
                raise GovernorError("budget exceeded: %.4f > %.4f"
                                    % (self.spent, self.budget))

    def status(self) -> Dict[str, Any]:
        return {"max_concurrent": self.max_concurrent, "active": self.active,
                "spent": self.spent, "budget": self.budget}