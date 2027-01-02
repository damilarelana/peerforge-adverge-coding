"""Associative memory triggers (Part 237).

A trigger is a keyword pattern that suggests a memory lookup. Generation is
deterministic: count matches, normalise confidence, return the strongest
triggers. A task with no trigger returns an empty list — it does not receive a
default retrieval it did not earn.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, Iterable, List, Mapping

TRIGGER_TABLE: Dict[str, tuple[str, ...]] = {
    "retry_policy": ("retry", "backoff", "timeout", "flaky", "intermittent"),
    "security_review": ("security", "auth", "token", "injection", "crypto"),
    "performance": ("latency", "throughput", "p95", "slow", "bottleneck"),
    "schema_change": ("migration", "schema", "database", "column", "index"),
    "api_contract": ("endpoint", "api", "contract", "payload", "versioning"),
    "concurrency": ("race", "deadlock", "thread", "async", "lock"),
    "testing": ("test", "coverage", "assert", "fixture", "mock"),
}


@dataclass(frozen=True)
class Trigger:
    name: str
    matched: tuple[str, ...]
    confidence: float

    def as_dict(self) -> Dict[str, object]:
        return {"name": self.name, "matched": list(self.matched),
                "confidence": self.confidence}


def generate(task_description: str, *,
             table: Mapping[str, Iterable[str]] | None = None,
             minimum_confidence: float = 0.2) -> List[Trigger]:
    text = (task_description or "").lower()
    table = table or TRIGGER_TABLE
    triggers: List[Trigger] = []
    for name, keywords in table.items():
        # Prefix match so "test" fires on "tests"/"testing"; a whole-word match
        # silently missed the most common inflections.
        matched = tuple(word for word in keywords
                        if re.search(r"\b%s\w*" % re.escape(word), text))
        if not matched:
            continue
        confidence = round(min(1.0, len(matched) / max(2, len(tuple(keywords))) + 0.2), 3)
        if confidence >= minimum_confidence:
            triggers.append(Trigger(name, matched, confidence))
    return sorted(triggers, key=lambda trigger: (-trigger.confidence, trigger.name))