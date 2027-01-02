"""Seeded verification ordering (Part 12.41, Part 21).

Runs a set of checks in a deterministic order derived from a seed, and reports
the order. The same seed produces the same order (REPRO-1), which matters when
a check's side effect (a cache, a migration) changes a later check's outcome.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterable, List, Tuple

DEFAULT_SEED = 42


def order(checks: Iterable[str], *, seed: int = DEFAULT_SEED) -> List[str]:
    return sorted(checks, key=lambda name: (
        hashlib.sha256(("%d:%s" % (seed, name)).encode()).hexdigest(), name))


def run(checks: Dict[str, Callable[[], Any]], *,
        seed: int = DEFAULT_SEED) -> Dict[str, Any]:
    names = order(checks, seed=seed)
    results = []
    for name in names:
        try:
            value = checks[name]()
            results.append({"check": name, "ok": bool(value),
                            "value": value, "error": ""})
        except Exception as exc:
            results.append({"check": name, "ok": False, "value": None,
                            "error": "%s: %s" % (type(exc).__name__, exc)})
    return {"seed": seed, "order": names, "results": results,
            "ok": all(row["ok"] for row in results),
            "failed": [row["check"] for row in results if not row["ok"]]}
