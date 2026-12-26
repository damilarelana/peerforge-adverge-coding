"""Pattern RSI (Part 49, Part 141).

Proposes a pattern from failures that recur with the same signature. One
occurrence is `provisional`; repeated ones are `supported`.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def propose(failures: Iterable[Dict[str, Any]], *, minimum: int = 2) -> Dict[str, Any]:
    if minimum < 2:
        raise ValueError("minimum must be >= 2")
    counts: Dict[str, int] = {}
    for row in failures:
        sig = str(row.get("signature", "")).strip()
        if sig:
            counts[sig] = counts.get(sig, 0) + 1
    proposals = []
    for sig, count in sorted(counts.items()):
        if count >= minimum:
            proposals.append({"signature": sig, "count": count,
                              "state": "supported"})
    return {"proposals": proposals, "count": len(proposals),
            "provisional": sorted(sig for sig, count in counts.items()
                                  if count < minimum)}
