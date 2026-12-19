"""Stage contracts (Part 8, Part 26).

A stage declares what it needs and what it promises. The contract check compares
the produced keys with the declared ones: a missing promise fails, and an
undeclared extra is reported rather than ignored.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Set


@dataclass(frozen=True)
class Contract:
    stage: str
    requires: Set[str] = field(default_factory=set)
    promises: Set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        if not self.stage.strip():
            raise ValueError("stage is required")


def check(contract: Contract, produced: Iterable[str],
          available: Iterable[str] = ()) -> Dict[str, Any]:
    have = set(available)
    got = set(produced)
    missing_inputs = sorted(contract.requires - have)
    missing_promises = sorted(contract.promises - got)
    extras = sorted(got - contract.promises)
    return {"stage": contract.stage, "ok": not missing_inputs and not missing_promises,
            "missing_inputs": missing_inputs, "missing_promises": missing_promises,
            "extra": extras}
