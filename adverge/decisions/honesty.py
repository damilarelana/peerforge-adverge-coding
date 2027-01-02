"""Honesty guards for persisted values (Parts 209, 248, 252).

A synthetic value may exist in a test, but it must not reach a ledger or a
report as if it were measured. The guard is deliberately small: provenance in,
refusal out.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping

SYNTHETIC_MARKERS = ("SYNTHETIC", "SYNTHETIC_FIXTURE", "TEST_FIXTURE")


class SyntheticValueError(ValueError):
    """A synthetic value was offered to a writer that requires evidence."""


def provenance_of(value: Any) -> str:
    if isinstance(value, Mapping):
        return str(value.get("provenance", "MEASURED"))
    return str(getattr(value, "provenance", "MEASURED"))


def require_measured(value: Any, *, sink: str = "report") -> Any:
    """Refuse a synthetic value at a writer boundary; pass measured data through."""
    provenance = provenance_of(value)
    if provenance.upper() in SYNTHETIC_MARKERS:
        raise SyntheticValueError(
            "%s refuses a %s value: evidence must be measured"
            % (sink, provenance))
    return value


def require_all_measured(values: Iterable[Any], *, sink: str = "report") -> list:
    rows = list(values)
    for value in rows:
        require_measured(value, sink=sink)
    return rows


def tag(value: Any, provenance: str) -> dict:
    """Attach provenance to a value for persistence."""
    provenance = provenance.upper()
    if provenance not in ("MEASURED", "DERIVED", "SYNTHETIC"):
        raise ValueError("unknown provenance: %s" % provenance)
    return {"value": value, "provenance": provenance}


def is_synthetic(value: Any) -> bool:
    return provenance_of(value).upper() in SYNTHETIC_MARKERS