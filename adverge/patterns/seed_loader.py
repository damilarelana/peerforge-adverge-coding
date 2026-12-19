"""Seed patterns (Part 49).

Loads the built-in seed catalogue and refuses duplicates by id. Loading is
explicit; there is no import-time registration.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List

from adverge.patterns.schema import Pattern

SEEDS = (
    Pattern("seed-red-before-green", "strategy",
            "Show the test failing before the change, and green after.",
            ["Part 38"], ["testing"]),
    Pattern("seed-failed-read", "failure",
            "A failed read is not an empty result; fail closed.",
            ["Part 356"], ["integrity"]),
    Pattern("seed-rail", "layout",
            "Eight surfaces, one mounted at a time; no left rail.",
            ["Part 341"], ["ui"]),
)


def seeds() -> List[Pattern]:
    return list(SEEDS)


def load(patterns: Iterable[Pattern]) -> Dict[str, Any]:
    rows = list(patterns)
    ids = [row.id for row in rows]
    duplicates = sorted({ident for ident in ids if ids.count(ident) > 1})
    return {"patterns": rows, "count": len(rows), "duplicates": duplicates,
            "ok": bool(rows) and not duplicates}
