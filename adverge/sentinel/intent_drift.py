"""Intent-drift detector (Part 325, Part 165).

Drift is measured against the run's own goal vocabulary, not a model's opinion:
token overlap between the goal and recent work, smoothed with an EWMA so one
off-topic message does not trip the sentinel.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Set

from adverge.sentinel.base import Detector, Observation

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "then",
    "when", "will", "have", "your", "should", "which", "they", "them",
    "write", "make", "add", "use", "using", "only", "also",
}


def terms(text: str) -> Set[str]:
    words = re.findall(r"[a-z][a-z0-9_]{3,}", (text or "").lower())
    return {word for word in words if word not in STOPWORDS}


def overlap(goal_terms: Set[str], text_terms: Set[str]) -> float:
    if not goal_terms or not text_terms:
        return 0.0
    return len(goal_terms & text_terms) / len(goal_terms)


class DriftDetector(Detector):
    name = "intent_drift"

    def __init__(self, *, threshold: float = 0.5, alpha: float = 0.4):
        if not 0.0 < alpha <= 1.0:
            raise ValueError("alpha must be in (0, 1]")
        self.threshold = float(threshold)
        self.alpha = float(alpha)
        self._drift = 0.0
        self._goal: Set[str] = set()

    def set_goal(self, goal: str) -> None:
        self._goal = terms(goal)

    def observe(self, observation: Observation) -> List[Dict[str, Any]]:
        if observation.goal:
            self._goal = terms(observation.goal)
        if not self._goal:
            return []
        similarity = overlap(self._goal, terms(observation.text))
        instant = 1.0 - similarity
        self._drift = round(self.alpha * instant + (1 - self.alpha) * self._drift, 4)
        if self._drift < self.threshold:
            return []
        return [{"kind": self.name, "score": self._drift,
                 "detail": "goal overlap %.2f" % similarity,
                 "source": self.name}]


def drift_series(observations: Iterable[str], goal: str, *,
                 threshold: float = 0.5) -> List[Dict[str, Any]]:
    detector = DriftDetector(threshold=threshold)
    detector.set_goal(goal)
    return [{"text": text, "signals": detector.observe(Observation(text=text))}
            for text in observations]