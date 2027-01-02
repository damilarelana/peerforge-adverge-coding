"""Target metric state (Part 361).

A configured target is compared by absolute distance against tolerance. When
disabled the state is `enabled: false` and `met` is `None`; unmet values render
as "not met", never as zero. Missing name/value while enabled is a hard error.
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class TargetMetricState:
    name: str
    value: Optional[float]
    tolerance: float = 0.0
    current: Optional[float] = None
    enabled: bool = True

    def to_dict(self) -> Dict:
        met: Optional[bool]
        if not self.enabled:
            met = None
        elif self.current is None or self.value is None:
            met = None
        else:
            met = abs(float(self.current) - float(self.value)) <= self.tolerance
        return {
            "name": self.name,
            "value": self.value,
            "tolerance": self.tolerance,
            "current": self.current,
            "enabled": self.enabled,
            "met": met,
        }


def _root(root: Path | str | None) -> Path:
    return Path(root) if root is not None else Path(__file__).resolve().parents[2]


def _state_path(task_id: str, root: Path | str | None) -> Path:
    return _root(root) / "tasks" / task_id / "research" / "targets.json"


def get_state(task_id: str, config: Optional[Dict] = None,
              root: Path | str | None = None) -> List[TargetMetricState]:
    target = (config or {}).get("target_metric") or {}
    path = _state_path(task_id, root)
    current: Dict[str, float] = {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            current = {str(k): float(v) for k, v in raw.items()
                       if isinstance(v, (int, float))}
    except (OSError, ValueError):
        current = {}
    if not target.get("enabled", False):
        return [TargetMetricState(name="disabled", value=None,
                                  enabled=False, current=None)]
    name = target.get("name")
    value = target.get("value")
    if not name or value is None:
        raise ValueError("target_metric enabled but name/value missing")
    return [TargetMetricState(name=str(name), value=float(value),
                              tolerance=float(target.get("tolerance", 0.0)),
                              current=current.get(str(name)))]


def record(task_id: str, values: Dict[str, float],
           root: Path | str | None = None) -> None:
    path = _state_path(task_id, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    existing: Dict[str, float] = {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            existing = {str(k): float(v) for k, v in raw.items()
                        if isinstance(v, (int, float))}
    except (OSError, ValueError):
        pass
    existing.update({str(k): float(v) for k, v in values.items()})
    fd, temporary = tempfile.mkstemp(dir=str(path.parent), prefix=".targets-",
                                     suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(existing, handle, indent=2, sort_keys=True)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


__all__ = ["TargetMetricState", "get_state", "record"]
