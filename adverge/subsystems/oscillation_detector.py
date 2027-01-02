"""Convergence oscillation detector (Part 3.7.4, OSC-1..3).

Flags round-to-round draft churn (A -> B -> A) using only string diff
(OSC-1: no AST parsing). The flag is telemetry only (OSC-2): it never blocks
convergence and never alters tiebreaker scoring. The churn score is
deterministic (OSC-3): difflib.SequenceMatcher is stable for identical
inputs (REPRO-1).
"""
from __future__ import annotations

import difflib
from typing import Any, Dict, List, Mapping, Tuple

DEFAULT_OSCILLATION = 0.3
DEFAULT_CONVERGENCE = 0.2


def normalised_edit_distance(a: str, b: str) -> float:
    """1 - SequenceMatcher.ratio(); 0.0 when both strings are empty."""
    if not a and not b:
        return 0.0
    return round(1.0 - difflib.SequenceMatcher(None, a, b).ratio(), 6)


def detect_oscillation(history: List[str],
                       oscillation_threshold: float = DEFAULT_OSCILLATION,
                       convergence_threshold: float = DEFAULT_CONVERGENCE
                       ) -> Tuple[bool, float]:
    """Detect oscillation in a per-agent draft history.

    Oscillation is detected when at least three rounds exist and the draft
    moved away from round 1 and then back near it:

        d(1,2) > oscillation_threshold
        d(2,3) > oscillation_threshold
        d(1,3) < convergence_threshold
    """
    if len(history) < 3:
        return False, 0.0
    d12 = normalised_edit_distance(history[0], history[1])
    d23 = normalised_edit_distance(history[1], history[2])
    d13 = normalised_edit_distance(history[0], history[2])
    churn = round((d12 + d23) / 2.0, 6)
    oscillating = (d12 > oscillation_threshold
                   and d23 > oscillation_threshold
                   and d13 < convergence_threshold)
    return oscillating, churn


def flags(histories: Mapping[str, List[str]],
          config: Mapping[str, Any] | None = None) -> Dict[str, Dict[str, Any]]:
    """Per-agent oscillation telemetry for a stage (OSC-2: never blocks)."""
    settings = (config or {}).get("oscillation_detector", {}) if isinstance(config, Mapping) else {}
    osc_threshold = float(settings.get("oscillation_threshold", DEFAULT_OSCILLATION))
    conv_threshold = float(settings.get("convergence_threshold", DEFAULT_CONVERGENCE))
    out: Dict[str, Dict[str, Any]] = {}
    for agent_id, history in sorted(histories.items()):
        oscillating, churn = detect_oscillation(
            list(history), osc_threshold, conv_threshold)
        out[agent_id] = {"oscillation_flag": oscillating, "churn_score": churn,
                         "rounds": len(history)}
    return out
