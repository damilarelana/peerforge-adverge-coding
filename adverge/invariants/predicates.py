"""Invariant predicates (Part 22).

Small reusable predicates. Each returns a bool and never raises on bad input; a
predicate that cannot judge returns False.
"""
from __future__ import annotations

from typing import Any


def positive(value: Any) -> bool:
    try:
        return float(value) > 0
    except (TypeError, ValueError):
        return False


def non_empty(value: Any) -> bool:
    try:
        return len(value) > 0
    except TypeError:
        return False


def within(value: Any, *, low: float, high: float) -> bool:
    try:
        return low <= float(value) <= high
    except (TypeError, ValueError):
        return False


def all_of(*predicates) -> bool:
    return all(bool(predicate) for predicate in predicates)
