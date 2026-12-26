"""Language abstraction check (Part 63, Part 132).

Finds provider and model names hard-coded in engine code. A concrete vendor name
in the engine couples it to one harness; the scan reports each occurrence so the
decision to couple is deliberate.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, Iterable, List

# Protocol families, used to detect vendor-shaped text in a draft. This is a
# detection vocabulary, not a routing allowlist: a record is refused at save
# time by `adverge/integrity/harness_trust.py`, not by this tuple.
VENDORS = ("openai", "anthropic", "deepseek", "google", "mistral", "cohere")  # protocol families, not routing
PATTERN = re.compile(r"\b(" + "|".join(VENDORS) + r")\b", re.IGNORECASE)
ALLOW = ("harnesses/", "config/", "tests/", "docs/")


def scan(files: Iterable[Path | str], *, allow: Iterable[str] = ALLOW) -> Dict[str, Any]:
    allowed = tuple(allow)
    findings: List[Dict[str, Any]] = []
    for raw in files:
        path = Path(raw)
        if any(part in str(path) for part in allowed):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            for match in PATTERN.finditer(line):
                findings.append({"path": str(path), "line": number,
                                 "vendor": match.group(1).lower()})
    return {"files": len(list(files)), "findings": findings, "ok": not findings}
