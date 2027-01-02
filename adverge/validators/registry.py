"""Validator registry (Part 328).

Only registered validators run. A validator that raises is recorded as an error
and the artefact is marked unchecked — a crash is not a clean bill of health.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, List

from adverge.validators.base import Report, Validator


class ValidatorRegistry:
    def __init__(self, validators: Iterable[Validator] = ()):
        self._validators: List[Validator] = []
        for validator in validators:
            self.register(validator)

    def register(self, validator: Validator) -> None:
        if any(existing.name == validator.name for existing in self._validators):
            raise ValueError("validator already registered: %s" % validator.name)
        self._validators.append(validator)

    def get(self, name: str) -> Validator | None:
        for validator in self._validators:
            if validator.name == name:
                return validator
        return None

    def names(self) -> List[str]:
        return [validator.name for validator in self._validators]

    def run(self, paths: Iterable[Path | str], *,
            only: Iterable[str] | None = None) -> Report:
        wanted = set(only) if only is not None else None
        report = Report()
        for raw in paths:
            path = Path(raw)
            text = None
            applied = False
            for validator in self._validators:
                if wanted is not None and validator.name not in wanted:
                    continue
                if not validator.applies(path):
                    continue
                if text is None:
                    try:
                        text = path.read_text(encoding="utf-8", errors="replace")
                    except OSError as exc:
                        report.errors.append("%s: %s" % (path, exc))
                        break
                applied = True
                try:
                    for finding in validator.check(path, text):
                        report.findings.append(
                            finding if finding.path else
                            type(finding)(finding.rule, finding.message,
                                          finding.severity, finding.line,
                                          str(path)))
                except Exception as exc:
                    report.errors.append("%s/%s: %s: %s"
                                         % (path, validator.name,
                                            type(exc).__name__, exc))
            (report.checked if applied else report.skipped).append(str(path))
        return report