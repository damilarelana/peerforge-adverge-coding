"""RSI guard (Parts 50, 232, 343).

The outer loop may tune plumbing; it may not tune the judge. Anything that
would change FREEZE-1 surfaces, mode count, convergence, tiebreaker weights,
or verification thresholds is rejected by name, not by convention.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping

FROZEN_TOKENS = ("freeze", "convergence", "tiebreaker", "weight", "threshold",
                 "mode", "verification", "gate", "prompt", "phase")

TUNABLE_BOUNDS: Dict[str, tuple[float, float]] = {
    "cache_max_entries": (16, 4096),
    "pool_size": (1, 64),
    "timeout_s": (1, 600),
    "batch_size": (1, 256),
    "prefetch_depth": (1, 32),
    "jitter_ms": (0, 5000),
}


def validate(proposal: Mapping[str, Any]) -> Dict[str, Any]:
    violations = []
    clamped: Dict[str, Any] = {}
    accepted: Dict[str, Any] = {}
    for key, value in proposal.items():
        lowered = str(key).lower()
        if any(token in lowered for token in FROZEN_TOKENS):
            violations.append({"key": key, "reason": "frozen surface"})
            continue
        if key not in TUNABLE_BOUNDS:
            violations.append({"key": key, "reason": "not on the tunable allowlist"})
            continue
        low, high = TUNABLE_BOUNDS[key]
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            violations.append({"key": key, "reason": "non-numeric value"})
            continue
        bounded = min(high, max(low, numeric))
        accepted[key] = bounded
        if bounded != numeric:
            clamped[key] = {"from": numeric, "to": bounded}
    return {"allowed": not violations, "violations": violations,
            "accepted": accepted, "clamped": clamped}


def assert_safe(proposal: Mapping[str, Any]) -> Dict[str, Any]:
    report = validate(proposal)
    if not report["allowed"]:
        raise PermissionError("RSI proposal rejected: %s"
                              % "; ".join(row["reason"] for row in report["violations"]))
    return report