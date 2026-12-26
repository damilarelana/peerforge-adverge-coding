"""Two-layer decision gate (Part 252, Part 266).

Layer 1 is deterministic policy: file scope, budget, allowlists, hard rules. It
may DENY or ABSTAIN, and it may not be overruled by layer 2. Layer 2 is a
calibrated score used only to confirm or abstain inside the band layer 1 left
open. An exception anywhere yields ABSTAIN, never ALLOW.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Mapping, Optional

from adverge.decisions.primitives import DecisionKind, Verdict, classify

Rule = Callable[[Mapping[str, Any]], Optional[Verdict]]


@dataclass
class TwoLayerGate:
    hard_rules: tuple[Rule, ...] = ()
    scorer: Optional[Callable[[Mapping[str, Any]], float]] = None
    allow_at: float = 0.8
    deny_at: float = 0.3

    def decide(self, features: Mapping[str, Any]) -> Verdict:
        try:
            for rule in self.hard_rules:
                verdict = rule(features)
                if verdict is not None:
                    return verdict
            if self.scorer is None:
                return Verdict(DecisionKind.ABSTAIN, 0.5,
                               "no layer-2 scorer configured")
            score = float(self.scorer(features))
            return classify(score, allow_at=self.allow_at, deny_at=self.deny_at,
                            reason="layer-2 calibrated score")
        except Exception as exc:  # a broken gate must not allow
            return Verdict(DecisionKind.ABSTAIN, 0.0,
                           "gate error: %s" % exc, "DERIVED")


def deny_rule(name: str, predicate: Callable[[Mapping[str, Any]], bool],
              reason: str) -> Rule:
    """Build a hard DENY rule from a predicate."""
    def rule(features: Mapping[str, Any]) -> Optional[Verdict]:
        if predicate(features):
            return Verdict(DecisionKind.DENY, 1.0, "%s: %s" % (name, reason))
        return None
    return rule


def abstain_rule(name: str, predicate: Callable[[Mapping[str, Any]], bool],
                 reason: str) -> Rule:
    def rule(features: Mapping[str, Any]) -> Optional[Verdict]:
        if predicate(features):
            return Verdict(DecisionKind.ABSTAIN, 0.5, "%s: %s" % (name, reason))
        return None
    return rule