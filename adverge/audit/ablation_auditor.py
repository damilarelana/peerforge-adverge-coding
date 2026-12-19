"""Ablation auditor (Part 126).

Ablation asks whether a change moved the metric more than noise would. The
auditor uses a paired bootstrap over per-item differences, seeded so the answer
is reproducible, and refuses samples too small to say anything.
"""
from __future__ import annotations

import random
from typing import Any, Dict, List, Sequence


class AblationError(ValueError):
    """The comparison cannot be made from the supplied evidence."""


def paired_diff(baseline: Sequence[float], candidate: Sequence[float]) -> List[float]:
    if len(baseline) != len(candidate):
        raise AblationError("paired samples must have equal length")
    if not baseline:
        raise AblationError("no samples")
    return [round(float(c) - float(b), 6) for b, c in zip(baseline, candidate)]


def bootstrap_ci(values: Sequence[float], *, samples: int = 2000,
                 seed: int = 0, alpha: float = 0.05) -> Dict[str, float]:
    if not values:
        raise AblationError("no values to bootstrap")
    if samples < 100:
        raise AblationError("samples must be >= 100 for a stable interval")
    if not 0.0 < alpha < 1.0:
        raise AblationError("alpha must be in (0, 1)")
    rng = random.Random(seed)
    count = len(values)
    means = []
    for _ in range(samples):
        total = 0.0
        for _ in range(count):
            total += values[rng.randrange(count)]
        means.append(total / count)
    means.sort()
    low_index = int((alpha / 2) * samples)
    high_index = min(samples - 1, int((1 - alpha / 2) * samples))
    return {"mean": round(sum(values) / count, 6),
            "low": round(means[low_index], 6),
            "high": round(means[high_index], 6)}


def audit(baseline: Sequence[float], candidate: Sequence[float], *,
          min_samples: int = 5, samples: int = 2000, seed: int = 0,
          alpha: float = 0.05) -> Dict[str, Any]:
    if len(baseline) < min_samples or len(candidate) < min_samples:
        raise AblationError("need at least %d paired samples, got %d/%d"
                            % (min_samples, len(baseline), len(candidate)))
    diffs = paired_diff(baseline, candidate)
    interval = bootstrap_ci(diffs, samples=samples, seed=seed, alpha=alpha)
    significant = interval["low"] > 0 or interval["high"] < 0
    direction = ("improved" if interval["mean"] > 0 else
                 "regressed" if interval["mean"] < 0 else "unchanged")
    return {"n": len(diffs), "mean_diff": interval["mean"],
            "ci": [interval["low"], interval["high"]], "alpha": alpha,
            "seed": seed, "significant": significant,
            "direction": direction if significant else "unchanged",
            "ok": (not significant) or direction == "improved",
            "diffs": diffs}