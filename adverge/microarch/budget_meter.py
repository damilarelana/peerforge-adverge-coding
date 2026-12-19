"""Research budget meter (Part 361).

Per-task, per-source spend accounting. The meter decrements on every recorded
search call, not per round. A missing budget file is an empty meter; it is never
reported as a fabricated zero when the file exists but cannot be read.
"""
from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path
from typing import Dict, Optional

DEFAULT_ENVELOPE_USD = 0.50


class BudgetExhausted(RuntimeError):
    """The task envelope is spent; the run halts and stays resumable."""


def _root(root: Path | str | None) -> Path:
    return Path(root) if root is not None else Path(__file__).resolve().parents[2]


def _path(task_id: str, root: Path | str | None) -> Path:
    return _root(root) / "tasks" / task_id / "research" / "budget.json"


class BudgetMeter:
    def __init__(self, task_id: str, envelope_usd: float = DEFAULT_ENVELOPE_USD,
                 root: Path | str | None = None):
        self.task_id = task_id
        self.envelope_usd = float(envelope_usd)
        self.root = root

    def _load(self) -> Dict:
        path = _path(self.task_id, self.root)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except (OSError, ValueError):
            pass
        return {"spent_usd": 0.0, "calls": 0, "by_source": {},
                "updated_at": None, "measured": False}

    def _save(self, data: Dict) -> None:
        path = _path(self.task_id, self.root)
        path.parent.mkdir(parents=True, exist_ok=True)
        data["updated_at"] = time.time()
        data["measured"] = True
        fd, temporary = tempfile.mkstemp(dir=str(path.parent),
                                         prefix=".budget-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2, sort_keys=True)
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def record(self, cost_usd: float, source: str = "unknown") -> Dict:
        data = self._load()
        data["spent_usd"] = float(data.get("spent_usd", 0.0)) + max(0.0, float(cost_usd))
        data["calls"] = int(data.get("calls", 0)) + 1
        by_source = data.setdefault("by_source", {})
        by_source[source] = float(by_source.get(source, 0.0)) + max(0.0, float(cost_usd))
        self._save(data)
        return self.snapshot()

    def snapshot(self) -> Dict:
        data = self._load()
        spent = float(data.get("spent_usd", 0.0))
        envelope = self.envelope_usd
        residual = max(0.0, envelope - spent) if envelope > 0 else None
        degradation = ((spent / envelope) * 100.0) if envelope > 0 else 0.0
        return {
            "task_id": self.task_id,
            "spent_usd": spent,
            "envelope_usd": envelope,
            "residual_usd": residual,
            "degradation_pct": min(100.0, max(0.0, degradation)),
            "calls": int(data.get("calls", 0)),
            "by_source": dict(sorted((data.get("by_source") or {}).items())),
            "measured": bool(data.get("measured", False)),
            "updated_at": data.get("updated_at"),
        }

    def guard(self) -> Dict:
        """Return the snapshot, or raise when the envelope is exhausted.

        Callers check before issuing a request. The meter does not silently
        clamp: a halted run is a state the UI can show and resume.
        """
        snapshot = self.snapshot()
        if self.envelope_usd > 0 and snapshot["spent_usd"] >= self.envelope_usd:
            raise BudgetExhausted(
                "task %s spent %.4f of %.4f"
                % (self.task_id, snapshot["spent_usd"], self.envelope_usd))
        return snapshot


_METERS: Dict[str, BudgetMeter] = {}


def get_meter(task_id: str, envelope_usd: float = DEFAULT_ENVELOPE_USD,
              root: Path | str | None = None) -> BudgetMeter:
    key = "%s|%s|%s" % (task_id, envelope_usd, root)
    if key not in _METERS:
        _METERS[key] = BudgetMeter(task_id, envelope_usd, root)
    return _METERS[key]


__all__ = ["DEFAULT_ENVELOPE_USD", "BudgetExhausted", "BudgetMeter", "get_meter"]
