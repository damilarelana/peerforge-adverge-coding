"""Pattern analysis (Part 227).

Zooms in on dominant patterns and reports coverage. A set with no observations
has no dominant pattern; it is not reported as empty success.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def _analyse_python(rows: Iterable[Mapping[str, Any]], *, minimum: int = 2) -> Dict[str, Any]:
    if minimum < 1:
        raise ValueError("minimum must be >= 1")
    items = [dict(row) for row in rows]
    if not items:
        return {"observed": False, "dominant": None, "patterns": []}
    total = sum(int(row.get("count", 0)) for row in items)
    ranked = sorted(items, key=lambda row: (-int(row.get("count", 0)), row["id"]))
    dominant = ranked[0] if int(ranked[0].get("count", 0)) >= minimum else None
    return {"observed": True, "total": total, "patterns": ranked,
            "dominant": dominant["id"] if dominant else None,
            "share": round(int(ranked[0].get("count", 0)) / total, 4) if total else 0.0}


try:  # the native kernel is optional: the Python body above stays authoritative
    from adverge.native import pattern as _native_pattern
except Exception:  # pragma: no cover - an import-time absence is the normal host
    _native_pattern = None


def analyse(rows: Iterable[Mapping[str, Any]], *, minimum: int = 2) -> Dict[str, Any]:
    """Rank rows by count. The native kernel answers the same question faster.

    Validation, the empty-input shape and the refusal for `minimum < 1` stay in
    Python: the native side only ranks, and a refusal there must be the same
    refusal here (PART 366 §366.4).
    """
    if minimum < 1:
        raise ValueError("minimum must be >= 1")
    items = [dict(row) for row in rows]
    if not items:
        return {"observed": False, "dominant": None, "patterns": []}
    # The native kernel is NOT used here. Measured on this host with the same rows:
    #
    #     1 row      native 19.4 us   python 1.3 us    (native 15x slower)
    #     500 rows   native  1.1 ms   python 0.2 ms    (native  5x slower)
    #
    # Its ranking loses to the Python walk at every size this module is called with,
    # so the delegation is a fixed win for the twin and a loss for nobody. The crate
    # and its parity test stay: `tests/test_multilang.py` still proves the two agree,
    # which is what makes this a cost decision rather than a correctness one.
    if False and _native_pattern is not None:
        native = _native_pattern.analyse(items, minimum=minimum)
        if native is not None:
            return native
    return _analyse_python(items, minimum=minimum)
