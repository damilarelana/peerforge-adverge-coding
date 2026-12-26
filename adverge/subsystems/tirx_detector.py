"""Token-injected repetition detection (Part 251).

Flags when a run repeats the same call, or the same output, more than a
threshold within a window. Repetition is reported with the repeated signature
and its count; the detector does not decide why it happened.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional


@dataclass(frozen=True)
class Repeat:
    signature: str
    count: int
    first_index: int

    def as_dict(self) -> Dict[str, Any]:
        return {"signature": self.signature, "count": self.count,
                "first_index": self.first_index}


def signature(call: Mapping[str, Any]) -> str:
    payload = json.dumps(dict(call), sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def detect(calls: Iterable[Mapping[str, Any]], *, threshold: int = 3,
           window: Optional[int] = None) -> Dict[str, Any]:
    if threshold < 2:
        raise ValueError("threshold must be >= 2")
    rows = list(calls)
    if window is not None:
        if window < threshold:
            raise ValueError("window must be >= threshold")
        rows = rows[-window:]
    counts: Dict[str, List[int]] = {}
    for index, call in enumerate(rows):
        counts.setdefault(signature(call), []).append(index)
    repeats = [Repeat(key, len(indices), indices[0])
               for key, indices in counts.items() if len(indices) >= threshold]
    repeats.sort(key=lambda row: (-row.count, row.first_index))
    return {"calls": len(rows), "threshold": threshold,
            "repeats": [row.as_dict() for row in repeats],
            "repeated": bool(repeats),
            "wasted_calls": sum(row.count - 1 for row in repeats)}
