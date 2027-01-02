"""Simplified Technical English compliance (Part 314).

A deterministic readability pass, not a grammar oracle: long sentences, banned
corporate verbs, and simple passive constructions are reported with a location
and a suggested rewrite. It is informational and non-blocking by default;
callers decide whether to gate on it.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List

MAX_WORDS = 25
BANNED = {
    "utilize": "use",
    "utilise": "use",
    "leverage": "use",
    "facilitate": "help",
    "commence": "start",
    "terminate": "end",
    "in order to": "to",
    "prior to": "before",
    "subsequent to": "after",
    "a majority of": "most",
}
PASSIVE = re.compile(r"\b(was|were|is|are|be|been|being)\s+([a-z]+ed)\b", re.IGNORECASE)
SENTENCE = re.compile(r"[^.!?]+[.!?]?")


def check(text: str, *, max_words: int = MAX_WORDS) -> Dict[str, Any]:
    violations: List[Dict[str, str]] = []
    sentences = [match.group(0).strip() for match in SENTENCE.finditer(text or "")
                 if match.group(0).strip()]
    for sentence in sentences:
        words = re.findall(r"[A-Za-z][A-Za-z'-]*", sentence)
        if len(words) > max_words:
            violations.append({"kind": "long-sentence",
                               "detail": "%d words" % len(words),
                               "suggestion": "split into two sentences",
                               "text": sentence[:120]})
    lowered = (text or "").lower()
    for phrase, replacement in BANNED.items():
        if phrase in lowered:
            violations.append({"kind": "banned-phrase", "detail": phrase,
                               "suggestion": replacement,
                               "text": phrase})
    for match in PASSIVE.finditer(text or ""):
        violations.append({"kind": "passive", "detail": match.group(0),
                           "suggestion": "name the actor",
                           "text": match.group(0)})
    total = max(1, len(sentences))
    score = round(max(0.0, 1.0 - len(violations) / (total * 2)), 3)
    return {"sentences": len(sentences), "violations": violations,
            "score": score, "ok": score >= 0.8 and not violations,
            "blocking": False}


def simplify(text: str) -> str:
    output = text
    for phrase, replacement in BANNED.items():
        output = re.sub(r"\b%s\b" % re.escape(phrase), replacement, output,
                        flags=re.IGNORECASE)
    return output