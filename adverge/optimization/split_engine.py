"""Work splitting and merging (Part 122, Part 133).

Splits a sequence into deterministic shards with a bounded size, then merges
results in original order. A merge with missing shards fails instead of
returning a short list.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Sequence, Tuple


@dataclass(frozen=True)
class Shard:
    index: int
    items: Tuple[Any, ...]

    def as_dict(self) -> Dict[str, Any]:
        return {"index": self.index, "size": len(self.items)}


def split(items: Sequence[Any], *, size: int = 4) -> List[Shard]:
    if size < 1:
        raise ValueError("size must be >= 1")
    return [Shard(index, tuple(items[start:start + size]))
            for index, start in enumerate(range(0, len(items), size))]


def merge(shards: Sequence[Shard], results: Dict[int, List[Any]]) -> Dict[str, Any]:
    missing = [shard.index for shard in shards if shard.index not in results]
    if missing:
        raise ValueError("missing results for shards: %s" % missing)
    merged: List[Any] = []
    for shard in sorted(shards, key=lambda row: row.index):
        merged.extend(results[shard.index])
    return {"items": len(merged), "shards": len(shards), "merged": merged}
