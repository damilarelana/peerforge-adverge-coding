"""Time helpers — one clock, UTC, RFC 3339.

Every timestamp written by the engine goes through here so that ledgers,
graphs, and run records sort lexicographically and compare across hosts.
Tests inject ``clock`` where determinism matters.
"""
from __future__ import annotations

import datetime as _dt
from typing import Optional

UTC = _dt.timezone.utc


def utc_now() -> _dt.datetime:
    """Current UTC time, second precision."""
    return _dt.datetime.now(UTC).replace(microsecond=0)


def iso(ts: Optional[_dt.datetime] = None) -> str:
    """RFC 3339 UTC string, e.g. ``2026-11-02T09:35:22Z``."""
    ts = ts or utc_now()
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=UTC)
    return ts.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse(value: str) -> _dt.datetime:
    """Parse an RFC 3339 / ISO-8601 timestamp into an aware UTC datetime."""
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    ts = _dt.datetime.fromisoformat(text)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=UTC)
    return ts.astimezone(UTC)


def age_days(value: str, now: Optional[_dt.datetime] = None) -> float:
    """Age in days of an ISO timestamp; negative ages are clamped to 0."""
    delta = (now or utc_now()) - parse(value)
    return max(0.0, delta.total_seconds() / 86400.0)


def stamp_slug(ts: Optional[_dt.datetime] = None) -> str:
    """Filesystem-safe UTC stamp: ``20261102T093522Z``."""
    return iso(ts).replace("-", "").replace(":", "")