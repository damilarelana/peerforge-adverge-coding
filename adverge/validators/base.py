"""Validator contract (Part 328).

A validator reads an artefact and returns findings. It never edits the artefact
and never returns a boolean: a finding names the rule, the line, and what is
wrong, so a later stage can pass it to a reviser.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List

SEVERITIES = ("info", "warning", "error")


@dataclass(frozen=True)
class Finding:
    rule: str
    message: str
    severity: str = "warning"
    line: int = 0
    path: str = ""

    def __post_init__(self) -> None:
        if self.severity not in SEVERITIES:
            raise ValueError("unknown severity: %s" % self.severity)

    def as_dict(self) -> Dict[str, Any]:
        return {"rule": self.rule, "message": self.message,
                "severity": self.severity, "line": self.line, "path": self.path}


class Validator:
    name = "validator"
    suffixes: tuple[str, ...] = ()

    def applies(self, path: Path) -> bool:
        return not self.suffixes or path.suffix in self.suffixes

    def check(self, path: Path, text: str) -> List[Finding]:
        raise NotImplementedError


@dataclass
class Report:
    findings: List[Finding] = field(default_factory=list)
    checked: List[str] = field(default_factory=list)
    skipped: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(finding.severity == "error" for finding in self.findings)

    def as_dict(self) -> Dict[str, Any]:
        counts = {severity: 0 for severity in SEVERITIES}
        for finding in self.findings:
            counts[finding.severity] += 1
        return {"ok": self.ok, "findings": [f.as_dict() for f in self.findings],
                "counts": counts, "checked": self.checked,
                "skipped": self.skipped, "errors": self.errors}