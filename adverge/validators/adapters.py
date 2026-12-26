"""Validator adapters (Part 328).

A one-line rule is a function, not a class. The adapter turns
``f(path, text) -> Iterable[Finding|str]`` into a validator; a string becomes an
``error`` finding with the rule name, so a rule cannot fail silently.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Iterable, List

from adverge.validators.base import Finding, Validator


class FunctionValidator(Validator):
    def __init__(self, name: str, function: Callable[..., Iterable],
                 *, suffixes: Iterable[str] = ()):
        if not callable(function):
            raise TypeError("validator function must be callable")
        self.name = name
        self._function = function
        self.suffixes = tuple(suffixes)

    def check(self, path: Path, text: str) -> List[Finding]:
        findings = []
        for row in self._function(path, text) or []:
            if isinstance(row, Finding):
                findings.append(row)
            else:
                findings.append(Finding(self.name, str(row), "error"))
        return findings


def single(rule: str, message: str, severity: str = "error") -> List[Finding]:
    return [Finding(rule, message, severity)]


def chain(*validators: Validator) -> Validator:
    """Combine validators into one that reports all of their findings."""
    class Chained(Validator):
        name = "chain"

        def applies(self, path: Path) -> bool:
            return all(validator.applies(path) for validator in validators)

        def check(self, path: Path, text: str) -> List[Finding]:
            findings: List[Finding] = []
            for validator in validators:
                findings.extend(validator.check(path, text))
            return findings

    Chained.name = "+".join(validator.name for validator in validators)
    return Chained()