"""Claim audit (Part 209, Part 209-ADDENDUM).

Reads a completion claim and reports what it asserts without support: absolute
words, numbers with no command, and claims that name no file. It does not judge
truth; it lists what a reviewer must check, so "verified" is not taken on faith.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List

ABSOLUTE = re.compile(r"\b(proven|guaranteed|always|never|impossible|"
                      r"100%|all cases|definitely)\b", re.IGNORECASE)
NUMBER = re.compile(r"\b\d+(?:\.\d+)?%?\b")
PATH = re.compile(r"\b[\w./-]+\.(?:py|js|mjs|md|json|yaml|yml|sqlite|service)\b")
COMMAND = re.compile(r"`[^`]+`|\$\s+\w+")


@dataclass(frozen=True)
class Finding:
    kind: str
    detail: str

    def as_dict(self) -> Dict[str, str]:
        return {"kind": self.kind, "detail": self.detail}


def audit(claim: str) -> Dict[str, Any]:
    text = claim or ""
    findings: List[Finding] = []
    for match in ABSOLUTE.finditer(text):
        findings.append(Finding("absolute-claim", match.group(0)))
    numbers = [match.group(0) for match in NUMBER.finditer(text)]
    commands = COMMAND.findall(text)
    if numbers and not commands:
        findings.append(Finding("uncited-number", ", ".join(numbers[:5])))
    if not PATH.search(text) and not commands:
        findings.append(Finding("no-artefact", "claim names no file or command"))
    return {"claims": len(findings), "findings": [f.as_dict() for f in findings],
            "ok": not findings, "numbers": numbers[:5],
            "commands": commands[:5]}


def summarise(findings: List[Dict[str, str]]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for finding in findings:
        counts[finding["kind"]] = counts.get(finding["kind"], 0) + 1
    return dict(sorted(counts.items()))
