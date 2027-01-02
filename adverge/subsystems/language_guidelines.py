"""Language guidelines (Part 63, Part 71).

Checks prose for hype, hedging, and unmeasurable adjectives. Findings name the
line and the word; the guideline set is explicit and extendable, and no line is
rewritten automatically.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Sequence

RULES = {
    "hype": ("revolutionary", "cutting-edge", "world-class", "seamless",
             "game-changing", "unparalleled", "best-in-class"),
    "hedge": ("maybe", "perhaps", "possibly", "might", "could be argued"),
    "vague": ("robust", "powerful", "significant", "various", "several"),
}


@dataclass(frozen=True)
class Finding:
    line: int
    rule: str
    word: str
    context: str

    def as_dict(self) -> Dict[str, Any]:
        return {"line": self.line, "rule": self.rule, "word": self.word,
                "context": self.context}


def _compile(words: Sequence[str]) -> re.Pattern:
    ordered = sorted(words, key=len, reverse=True)
    return re.compile(r"\b(" + "|".join(re.escape(word) for word in ordered) + r")\b",
                      re.IGNORECASE)


COMPILED = {rule: _compile(words) for rule, words in RULES.items()}


def check(text: str, *, rules: Iterable[str] = tuple(RULES)) -> Dict[str, Any]:
    findings: List[Finding] = []
    for number, line in enumerate((text or "").splitlines(), start=1):
        for rule in rules:
            pattern = COMPILED.get(rule)
            if pattern is None:
                raise ValueError("unknown rule: %s" % rule)
            for match in pattern.finditer(line):
                findings.append(Finding(number, rule, match.group(0).lower(),
                                        line.strip()[:160]))
    counts: Dict[str, int] = {}
    for finding in findings:
        counts[finding.rule] = counts.get(finding.rule, 0) + 1
    return {"ok": not findings, "findings": [f.as_dict() for f in findings],
            "by_rule": dict(sorted(counts.items()))}


def clean(text: str) -> bool:
    return check(text)["ok"]
