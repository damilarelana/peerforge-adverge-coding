"""Parameter sweep (Part 219, Part 52).

A sweep is a bounded cartesian product. The runner refuses a grid larger than
its cap instead of quietly truncating it: a truncated sweep looks complete and
is not.
"""
from __future__ import annotations

import itertools
from typing import Any, Callable, Dict, Iterable, List, Mapping, Sequence


class SweepError(ValueError):
    """A grid or budget that cannot be honoured."""


def expand(grid: Mapping[str, Sequence[Any]]) -> List[Dict[str, Any]]:
    keys = sorted(grid)
    if not keys:
        return [{}]
    for key in keys:
        if not grid[key]:
            raise SweepError("parameter %r has no values" % key)
    return [dict(zip(keys, values))
            for values in itertools.product(*(grid[key] for key in keys))]


def run_sweep(grid: Mapping[str, Sequence[Any]],
              run_fn: Callable[[Dict[str, Any]], float], *,
              max_runs: int = 50) -> Dict[str, Any]:
    combinations = expand(grid)
    if len(combinations) > max_runs:
        raise SweepError("grid has %d combinations, cap is %d"
                         % (len(combinations), max_runs))
    rows: List[Dict[str, Any]] = []
    for params in combinations:
        try:
            score = float(run_fn(dict(params)))
            error = None
        except Exception as exc:
            score = None
            error = "%s: %s" % (type(exc).__name__, exc)
        rows.append({"params": params, "score": score, "error": error})
    scored = [row for row in rows if row["score"] is not None]
    best = None
    if scored:
        best = min(scored, key=lambda row: (-row["score"], str(row["params"])))
    return {"runs": len(rows), "scored": len(scored),
            "failed": len(rows) - len(scored), "rows": rows,
            "best": best, "grid_size": len(combinations)}


def top_k(report: Mapping[str, Any], k: int = 5) -> List[Dict[str, Any]]:
    rows = [row for row in report.get("rows", []) if row.get("score") is not None]
    rows.sort(key=lambda row: (-row["score"], str(row["params"])))
    return rows[:max(1, k)]