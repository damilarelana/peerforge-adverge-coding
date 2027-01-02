"""Per-task cost tracking with a hard cap (Part 3.7, SYS-17, Part 356.5).

Pricing is per 1M tokens and is configuration-owned. When the cap is exceeded
the tracker reports ``BUDGET_STOPPED`` (never a quiet completion).
"""
from __future__ import annotations

import json
import threading
from pathlib import Path

from adverge.state_paths import tasks_dir
from typing import Any, Dict, Mapping, Optional

from adverge import timeutil
from adverge.obs.contracts import budget_status

DEFAULT_PRICES = {"input": 0.14, "output": 0.28}  # USD per 1M tokens


class BudgetStopped(RuntimeError):
    """Raised when a caller asks to spend past the cap."""

    status = "BUDGET_STOPPED"


class CostTracker:
    """Thread-safe token/cost accumulator persisted next to the task."""

    def __init__(self, task_id: str, task_dir: Optional[Path] = None,
                 cap_usd: Optional[float] = None,
                 prices: Optional[Mapping[str, float]] = None):
        self.task_id = task_id
        self.task_dir = Path(task_dir) if task_dir else tasks_dir() / task_id
        self.task_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.task_dir / "cost.json"
        self.cap_usd = float(cap_usd) if cap_usd is not None else None
        self.prices = dict(DEFAULT_PRICES)
        if prices:
            self.prices.update({k: float(v) for k, v in prices.items()})
        self._lock = threading.RLock()
        self.state: Dict[str, Any] = {
            "task_id": task_id, "input_tokens": 0, "output_tokens": 0,
            "cost_usd": 0.0, "agents": {}, "stopped": False,
        }
        if self.path.exists():
            try:
                self.state.update(json.loads(self.path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                pass

    # ------------------------------------------------------------- spend
    def charge(self, agent_id: str, input_tokens: int, output_tokens: int,
               *, check_cap: bool = True) -> Dict[str, Any]:
        with self._lock:
            if self.cap_usd is not None and self.state.get("stopped"):
                raise BudgetStopped("budget already stopped for %s" % self.task_id)
            cost = (max(0, int(input_tokens)) / 1e6 * self.prices.get("input", 0.0)
                    + max(0, int(output_tokens)) / 1e6 * self.prices.get("output", 0.0))
            self.state["input_tokens"] += max(0, int(input_tokens))
            self.state["output_tokens"] += max(0, int(output_tokens))
            self.state["cost_usd"] = round(float(self.state["cost_usd"]) + cost, 8)
            agent = self.state["agents"].setdefault(
                agent_id, {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0})
            agent["input_tokens"] += max(0, int(input_tokens))
            agent["output_tokens"] += max(0, int(output_tokens))
            agent["cost_usd"] = round(agent["cost_usd"] + cost, 8)
            status = budget_status(self.state["cost_usd"], self.cap_usd)
            if check_cap and status["state"] == "BUDGET_STOPPED":
                self.state["stopped"] = True
                self.save()
                raise BudgetStopped(
                    "budget cap %.4f exceeded: %.4f" % (self.cap_usd,
                                                       self.state["cost_usd"]))
            self.save()
            return self.snapshot()

    def status(self) -> Dict[str, Any]:
        status = budget_status(self.state["cost_usd"], self.cap_usd)
        status.update({"task_id": self.task_id,
                       "input_tokens": self.state["input_tokens"],
                       "output_tokens": self.state["output_tokens"]})
        return status

    def snapshot(self) -> Dict[str, Any]:
        return json.loads(json.dumps(self.state))

    def save(self) -> Path:
        payload = dict(self.state)
        payload["updated_at"] = timeutil.iso()
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        tmp.replace(self.path)
        return self.path

    def tokens_for(self, agent_id: str) -> int:
        agent = self.state["agents"].get(agent_id, {})
        return int(agent.get("input_tokens", 0)) + int(agent.get("output_tokens", 0))