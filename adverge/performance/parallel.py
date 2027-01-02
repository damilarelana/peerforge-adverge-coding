"""Bounded parallel map (Part 215, Part 131).

Concurrency is capped, results keep input order, and one failing item does not
cancel the others. The caller gets a per-item outcome, so a partial batch is
visible rather than being replaced by one exception.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence

DEFAULT_WORKERS = 4
MAX_WORKERS = 16


@dataclass
class ItemResult:
    index: int
    ok: bool
    value: Any = None
    error: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {"index": self.index, "ok": self.ok, "value": self.value,
                "error": self.error}


@dataclass
class BatchResult:
    items: List[ItemResult] = field(default_factory=list)
    workers: int = DEFAULT_WORKERS

    @property
    def ok(self) -> bool:
        return all(item.ok for item in self.items)

    def values(self) -> List[Any]:
        return [item.value for item in self.items]

    def failures(self) -> List[ItemResult]:
        return [item for item in self.items if not item.ok]

    def as_dict(self) -> Dict[str, Any]:
        return {"ok": self.ok, "count": len(self.items),
                "failed": len(self.failures()), "workers": self.workers,
                "items": [item.as_dict() for item in self.items]}


def _workers(value: Optional[int]) -> int:
    if value is None:
        return DEFAULT_WORKERS
    return max(1, min(int(value), MAX_WORKERS))


def map_bounded(function: Callable[[Any], Any], items: Sequence[Any], *,
                workers: Optional[int] = None) -> BatchResult:
    """Run ``function`` over ``items`` with at most ``workers`` in flight."""
    pool = _workers(workers)
    rows: List[ItemResult] = [ItemResult(index=index, ok=False)
                              for index in range(len(items))]
    if not items:
        return BatchResult(rows, pool)
    with ThreadPoolExecutor(max_workers=pool) as executor:
        futures = {executor.submit(function, item): index
                   for index, item in enumerate(items)}
        for future in as_completed(futures):
            index = futures[future]
            try:
                rows[index] = ItemResult(index, True, future.result())
            except Exception as exc:
                rows[index] = ItemResult(index, False, None,
                                         "%s: %s" % (type(exc).__name__, exc))
    return BatchResult(rows, pool)


def pmap(function: Callable[[Any], Any], items: Sequence[Any], *,
         workers: Optional[int] = None) -> List[Any]:
    """Values in input order; raises the first failure after the batch completes."""
    result = map_bounded(function, items, workers=workers)
    if not result.ok:
        first = result.failures()[0]
        raise RuntimeError("item %d failed: %s" % (first.index, first.error))
    return result.values()
