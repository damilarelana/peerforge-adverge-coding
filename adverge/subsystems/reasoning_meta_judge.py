"""Reasoning meta-judgement (Part 30).

Looks for unsupported leaps in a reasoning trace: an assertion of causation with
no evidence sentence, and a conclusion that names no observation. The judge is
pattern-based and explicit; it flags for review, it does not certify.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List

CAUSAL = re.compile(r"\b(because|therefore|thus|hence|so that|due to|causes?)\b",
                    re.IGNORECASE)
EVIDENCE = re.compile(r"\b(because|since|observed|measured|log|trace|test|"
                      r"line \d+|exit code)\b", re.IGNORECASE)
CONCLUSION = re.compile(r"\b(must|should|will|is broken|is correct|proves?)\b",
                        re.IGNORECASE)


def judge(trace: str) -> Dict[str, Any]:
    lines = [line.strip() for line in (trace or "").splitlines() if line.strip()]
    findings: List[Dict[str, Any]] = []
    for index, line in enumerate(lines, start=1):
        if CAUSAL.search(line) and not EVIDENCE.search(line):
            findings.append({"line": index, "kind": "unsupported-causal",
                             "text": line[:160]})
        if CONCLUSION.search(line) and not EVIDENCE.search(line) and CAUSAL.search(line):
            findings.append({"line": index, "kind": "conclusion-without-observation",
                             "text": line[:160]})
    return {"lines": len(lines), "findings": findings,
            "ok": bool(lines) and not findings,
            "review": bool(findings)}


def supported_ratio(trace: str) -> float:
    lines = [line for line in (trace or "").splitlines() if line.strip()]
    if not lines:
        return 0.0
    supported = sum(1 for line in lines
                    if EVIDENCE.search(line) or not CAUSAL.search(line))
    return round(supported / len(lines), 4)
