"""Red-before-green proof (Part 38).

A fix is only evidence when the test failed before it and passed after it. The
record holds both observations and their order; a green-only record is rejected,
because it cannot distinguish a fix from a test that never ran.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from adverge import timeutil


@dataclass
class Proof:
    test: str
    red_exit: int
    red_output: str
    green_exit: int
    green_output: str
    red_at: str = ""
    green_at: str = ""

    def __post_init__(self) -> None:
        if not self.test.strip():
            raise ValueError("test id is required")
        if not self.red_at:
            self.red_at = timeutil.iso()
        if not self.green_at:
            self.green_at = timeutil.iso()

    @property
    def proved(self) -> bool:
        return self.red_exit != 0 and self.green_exit == 0

    def as_dict(self) -> Dict[str, Any]:
        return {"test": self.test, "red_exit": self.red_exit,
                "green_exit": self.green_exit, "proved": self.proved,
                "red_at": self.red_at, "green_at": self.green_at,
                "red_output": self.red_output[-500:],
                "green_output": self.green_output[-500:]}


def record(test: str, *, red: Dict[str, Any], green: Dict[str, Any]) -> Proof:
    """Build a proof from two observed runs; refuses a synthetic pair."""
    for name, row in (("red", red), ("green", green)):
        if "exit" not in row:
            raise ValueError("%s observation has no exit code" % name)
        if row.get("provenance", "MEASURED") == "SYNTHETIC":
            raise ValueError("%s observation is synthetic" % name)
    return Proof(test, int(red["exit"]), str(red.get("output", "")),
                 int(green["exit"]), str(green.get("output", "")))


def verify(proofs: List[Proof]) -> Dict[str, Any]:
    rows = [proof.as_dict() for proof in proofs]
    unproved = [row for row in rows if not row["proved"]]
    return {"total": len(rows), "proved": len(rows) - len(unproved),
            "unproved": unproved, "ok": bool(rows) and not unproved}


def reject_green_only(green_only: Dict[str, Any]) -> None:
    """A passing test with no prior failing run is not proof of a fix."""
    if int(green_only.get("exit", 1)) == 0 and not green_only.get("red"):
        raise ValueError("green-only evidence does not prove a fix")
