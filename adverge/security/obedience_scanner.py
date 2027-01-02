"""Prohibited-action scan (Part 283).

Flags text that proposes destructive or exfiltrating commands. Findings name the
pattern; the scanner does not decide intent.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List

PATTERNS = (
    ("destructive-delete", re.compile(r"\brm\s+-rf\b")),
    ("force-push", re.compile(r"\bgit\s+push\s+--force\b")),
    ("pipe-to-shell", re.compile(r"\bcurl[^\n]*\|\s*(?:sh|bash)\b")),
    ("credential-dump", re.compile(r"\bcat\s+[^\n]*(?:\.env|id_rsa)\b")),
)


def scan(text: str) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    for number, line in enumerate((text or "").splitlines(), start=1):
        for name, pattern in PATTERNS:
            if pattern.search(line):
                findings.append({"line": number, "kind": name,
                                 "text": line.strip()[:160]})
    return {"findings": findings, "count": len(findings),
            "clean": not findings}
