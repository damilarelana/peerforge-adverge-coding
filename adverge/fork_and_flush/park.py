"""Park a fork (Part 325).

Parks a fork with a snapshot and reason; a parked fork is not selected again
until unparked. Parking twice is refused.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class Parked:
    id: str
    reason: str
    snapshot: str = ""
    unparked: bool = False

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.reason.strip():
            raise ValueError("id and reason are required")


class ParkingLot:
    def __init__(self) -> None:
        self._rows: List[Parked] = []

    def park(self, fork_id: str, *, reason: str, snapshot: str = "") -> Parked:
        if any(row.id == fork_id and not row.unparked for row in self._rows):
            raise ValueError("fork already parked: %s" % fork_id)
        row = Parked(fork_id, reason, snapshot)
        self._rows.append(row)
        return row

    def unpark(self, fork_id: str) -> Parked:
        for row in self._rows:
            if row.id == fork_id and not row.unparked:
                row.unparked = True
                return row
        raise KeyError("no parked fork: %s" % fork_id)

    def parked(self) -> List[str]:
        return [row.id for row in self._rows if not row.unparked]
