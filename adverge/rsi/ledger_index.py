"""RSI ledger index (Part 141).

Indexes RSI records by round and outcome. A round with no record is absent, not
reported as unchanged.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def build(records: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    by_round: Dict[int, Dict[str, Any]] = {}
    for record in records:
        round_index = int(record.get("round", 0))
        if round_index < 1:
            continue
        by_round[round_index] = dict(record)
    accepted = sum(1 for row in by_round.values() if row.get("accepted"))
    return {"rounds": len(by_round), "accepted": accepted,
            "rejected": len(by_round) - accepted,
            "by_round": dict(sorted(by_round.items()))}
