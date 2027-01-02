"""Focus signals (Part 165).

focus.drift   DRIFTED   -> redirect (kill escalation is opt-in elsewhere)
focus.tangent TANGENTIAL -> log

Both are deterministic and never raise (FOCUS-1). Neither can kill on its own
(FOCUS-3), and declared exploration exempts drift for its TTL (FOCUS-6).
"""
from __future__ import annotations

from typing import Optional, Sequence

from adverge.sentinel.focus.base import (ExplorationIntent, FocusResult,
                                         PlanAnchor)

CONFIG = {"drift_threshold": 0.15, "drift_window": 3, "tangent_threshold": 0.5}


def _thresholds(config) -> dict:
    cfg = dict(CONFIG)
    values = ((config or {}).get("sentinel", {}) or {}).get("focus", {}) or {}
    for key in cfg:
        if key in values:
            cfg[key] = values[key]
    return cfg


def _sustain(texts: Sequence[str], anchor: PlanAnchor, threshold: float) -> int:
    count = 0
    for text in reversed(list(texts)):
        if anchor.similarity(text) < threshold:
            count += 1
        else:
            break
    return count


class FocusDriftSignal:
    id = "focus.drift"
    description = "Agent has been off-plan for a sustained window."
    action = "redirect"

    def observe(self, texts: Sequence[str], anchor: PlanAnchor,
                intent: Optional[ExplorationIntent] = None,
                config: Optional[dict] = None) -> FocusResult:
        cfg = _thresholds(config)
        index = len(texts) - 1
        if intent is not None and intent.active_at(max(0, index)):
            return FocusResult(self.id, "ALIGNED", "none", 1.0, 0,
                               {"exempted_by": intent.reason},
                               "exploration declared")
        sustained = _sustain(texts, anchor, float(cfg["drift_threshold"]))
        if sustained >= int(cfg["drift_window"]):
            return FocusResult(self.id, "DRIFTED", "redirect", 0.0, sustained,
                               {"threshold": cfg["drift_threshold"]},
                               "sustained off-plan work")
        return FocusResult(self.id, "ALIGNED", "none",
                           anchor.similarity(texts[-1]) if texts else 1.0,
                           sustained)


class FocusTangentSignal:
    id = "focus.tangent"
    description = "Agent has stepped off-plan but not for long enough to redirect."
    action = "log"

    def observe(self, texts: Sequence[str], anchor: PlanAnchor,
                intent: Optional[ExplorationIntent] = None,
                config: Optional[dict] = None) -> FocusResult:
        cfg = _thresholds(config)
        if intent is not None and intent.active_at(max(0, len(texts) - 1)):
            return FocusResult(self.id, "ALIGNED", "none", 1.0, 0,
                               {"exempted_by": intent.reason})
        sustained = _sustain(texts, anchor, float(cfg["tangent_threshold"]))
        if sustained > 0:
            return FocusResult(self.id, "TANGENTIAL", "log", 0.0, sustained,
                               {"threshold": cfg["tangent_threshold"]})
        return FocusResult(self.id, "ALIGNED", "none", 1.0, 0)
