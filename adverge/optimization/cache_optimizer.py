"""Cache policy comparison (Part 122).

Runs an access trace through LRU and LFU simulations and reports hit rates. The
recommendation is made only when one policy clearly wins; a tie is reported as a
tie, not as a default choice.
"""
from __future__ import annotations

from collections import OrderedDict, Counter
from typing import Any, Dict, Iterable, List


def simulate(trace: Iterable[str], *, capacity: int, policy: str) -> Dict[str, Any]:
    if capacity < 1:
        raise ValueError("capacity must be >= 1")
    if policy not in ("lru", "lfu"):
        raise ValueError("policy must be lru or lfu")
    hits = misses = 0
    if policy == "lru":
        cache: "OrderedDict[str, int]" = OrderedDict()
        for key in trace:
            if key in cache:
                hits += 1
                cache.move_to_end(key)
            else:
                misses += 1
                cache[key] = 1
                if len(cache) > capacity:
                    cache.popitem(last=False)
    else:
        cache_counts: Counter = Counter()
        for key in trace:
            if cache_counts[key] > 0:
                hits += 1
                cache_counts[key] += 1
            else:
                misses += 1
                if len(cache_counts) >= capacity:
                    victim = min(cache_counts, key=lambda k: (cache_counts[k], k))
                    del cache_counts[victim]
                cache_counts[key] = 1
    total = hits + misses
    return {"policy": policy, "capacity": capacity, "hits": hits,
            "misses": misses, "hit_rate": round(hits / total, 4) if total else 0.0}


def recommend(trace: Iterable[str], *, capacity: int) -> Dict[str, Any]:
    rows = list(trace)
    lru = simulate(rows, capacity=capacity, policy="lru")
    lfu = simulate(rows, capacity=capacity, policy="lfu")
    if lru["hit_rate"] == lfu["hit_rate"]:
        winner = "tie"
    else:
        winner = "lru" if lru["hit_rate"] > lfu["hit_rate"] else "lfu"
    return {"lru": lru, "lfu": lfu, "winner": winner,
            "delta": round(abs(lru["hit_rate"] - lfu["hit_rate"]), 4)}
