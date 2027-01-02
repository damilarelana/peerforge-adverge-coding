"""Failure classification and the action it implies (Part 56).

The same text is often retried, rerouted, or handed to a human depending on
what actually failed. This filter is deterministic and conservative: an
unrecognised failure is not retried silently; it is escalated.

Categories and default actions:

    timeout      -> retry      (transient)
    rate_limit   -> retry      (with a delay, never immediately)
    network      -> retry      (reroute first if a route exists)
    parse/syntax -> fix        (the draft is wrong; retrying changes nothing)
    assertion    -> fix        (tests disagree with the draft)
    missing_dep  -> fix        (environment or import is wrong)
    permission   -> escalate   (configuration/ownership; a human decides)
    disk         -> escalate   (capacity; a human decides)
    unknown      -> escalate   (never a silent retry)
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping

PATTERNS = (
    ("timeout", re.compile(r"(timed out|timeout|deadline exceeded)", re.I)),
    ("rate_limit", re.compile(r"(rate.?limit|429|too many requests|quota)", re.I)),
    ("network", re.compile(r"(connection refused|connection reset|network|dns|"
                           r"unreachable|econnrefused|ssl)", re.I)),
    ("parse", re.compile(r"(syntaxerror|syntax error|parse error|invalid json|"
                         r"indentationerror)", re.I)),
    ("assertion", re.compile(r"(assertionerror|assert .* failed|expected .* got)", re.I)),
    ("missing_dep", re.compile(r"(modulenotfounderror|importerror|no module named|"
                               r"command not found)", re.I)),
    ("permission", re.compile(r"(permission denied|eacces|unauthorized|401|403)", re.I)),
    ("disk", re.compile(r"(no space left|disk full|enospc)", re.I)),
)
ACTIONS = {
    "timeout": "retry",
    "rate_limit": "retry",
    "network": "retry",
    "parse": "fix",
    "assertion": "fix",
    "missing_dep": "fix",
    "permission": "escalate",
    "disk": "escalate",
    "unknown": "escalate",
}
RETRYABLE = {"timeout", "rate_limit", "network"}


@dataclass(frozen=True)
class Failure:
    category: str
    action: str
    retryable: bool
    evidence: str

    def as_dict(self) -> Dict[str, Any]:
        return {"category": self.category, "action": self.action,
                "retryable": self.retryable, "evidence": self.evidence}


def classify(text: str) -> str:
    body = text or ""
    for name, pattern in PATTERNS:
        match = pattern.search(body)
        if match:
            return name
    return "unknown"


def inspect(text: str) -> Failure:
    category = classify(text)
    evidence = ""
    for line in (text or "").splitlines():
        if _matches(line):
            evidence = line.strip()[:300]
            break
    return Failure(category, ACTIONS.get(category, "escalate"),
                   category in RETRYABLE, evidence)


def _matches(line: str) -> bool:
    return any(pattern.search(line) for _, pattern in PATTERNS)


def action_for(text: str) -> str:
    return inspect(text).action


def summarise(failures: Iterable[Failure]) -> Dict[str, Any]:
    rows = list(failures)
    counts: Dict[str, int] = {}
    for row in rows:
        counts[row.category] = counts.get(row.category, 0) + 1
    return {"total": len(rows),
            "by_category": dict(sorted(counts.items())),
            "retryable": sum(1 for row in rows if row.retryable),
            "escalate": sum(1 for row in rows if row.action == "escalate")}
