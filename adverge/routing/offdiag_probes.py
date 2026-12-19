"""Off-diagonal probing (Part 125).

Most traffic goes to the best-known route; a seeded fraction explores the others
so their estimates can improve. The exploration rate is explicit and the choice
is reproducible from the seed.
"""
from __future__ import annotations

import random
from typing import Any, Dict, List, Sequence

DEFAULT_SEED = 42


def choose(routes: Sequence[str], *, best: str, rate: float = 0.1,
           seed: int = DEFAULT_SEED) -> Dict[str, Any]:
    if not 0.0 <= rate <= 1.0:
        raise ValueError("rate must be in [0, 1]")
    options = [route for route in routes if route != best]
    if not options or rate == 0.0:
        return {"choice": best, "explored": False, "rate": rate}
    rng = random.Random(seed)
    if rng.random() < rate:
        return {"choice": options[rng.randrange(len(options))],
                "explored": True, "rate": rate, "seed": seed}
    return {"choice": best, "explored": False, "rate": rate, "seed": seed}


def schedule(routes: Sequence[str], *, best: str, rounds: int,
             rate: float = 0.1, seed: int = DEFAULT_SEED) -> Dict[str, Any]:
    if rounds < 0:
        raise ValueError("rounds must be non-negative")
    rows = [choose(routes, best=best, rate=rate, seed=seed + index)["choice"]
            for index in range(rounds)]
    return {"rounds": rows, "explored": sum(1 for row in rows if row != best)}
