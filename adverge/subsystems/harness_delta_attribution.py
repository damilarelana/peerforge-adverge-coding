"""Harness delta attribution (Part 361).

Separates a measured gain into generalizable transfer, overfit, and test-time
scaling instead of attributing every improvement to the new harness. When the
equal-compute control is absent the test-time component is not invented; the
result is marked `control_missing`.

Stdlib only. No placeholders.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional


class HarnessDeltaAttribution:
    def __init__(self, config: Dict, task_dir: Path):
        self.config = config or {}
        self.enabled = bool(self.config.get("enabled", False))
        self.holdout_dir = Path(self.config.get("holdout_dir", "eval/holdout"))
        self.task_dir = Path(task_dir)
        self.threshold = float(
            self.config.get("require_generalizable_threshold", 0.1))

    def decompose(self, baseline_score: float, evolved_score: float,
                  holdout_score: float, compute_ratio: float = 1.0,
                  control_score: Optional[float] = None) -> Dict:
        if not self.enabled:
            return {"status": "disabled"}
        try:
            baseline = float(baseline_score)
            evolved = float(evolved_score)
            holdout = float(holdout_score)
            ratio = float(compute_ratio)
        except (TypeError, ValueError) as exc:
            raise ValueError("scores and compute_ratio must be numeric") from exc
        if ratio < 0:
            raise ValueError("compute_ratio must be non-negative")

        observed_gain = evolved - baseline
        overfit = max(0.0, evolved - holdout)
        control_missing = control_score is None
        if control_missing:
            test_time_scaling = 0.0
            generalizable = max(0.0, holdout - baseline)
        else:
            control = float(control_score)
            test_time_scaling = max(0.0, control - baseline)
            generalizable = max(0.0, holdout - control)

        total = overfit + test_time_scaling + generalizable
        if total > 0:
            shares = {
                "overfit": overfit / total,
                "test_time_scaling": test_time_scaling / total,
                "generalizable": generalizable / total,
            }
        else:
            shares = {"overfit": 0.0, "test_time_scaling": 0.0,
                      "generalizable": 0.0}

        residual = observed_gain - (
            overfit + test_time_scaling + generalizable)
        return {
            "observed_gain": observed_gain,
            "delta": {
                "overfit": overfit,
                "test_time_scaling": test_time_scaling,
                "generalizable": generalizable,
            },
            "shares": shares,
            "control_missing": control_missing,
            "residual": residual,
            "significant": (not control_missing
                            and generalizable > 0
                            and shares["generalizable"] >= self.threshold),
        }


__all__ = ["HarnessDeltaAttribution"]
