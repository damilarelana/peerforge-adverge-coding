"""Paper backing store (Part 63).

Records paper-grounding entries with a source id and a locator. An entry without
a locator is unverifiable and is stored as such.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass
class Grounding:
    claim_id: str
    source: str
    locator: str = ""

    def __post_init__(self) -> None:
        if not self.claim_id.strip() or not self.source.strip():
            raise ValueError("claim_id and source are required")

    @property
    def verifiable(self) -> bool:
        return bool(self.locator.strip())

    def as_dict(self) -> Dict[str, Any]:
        return {"claim_id": self.claim_id, "source": self.source,
                "locator": self.locator, "verifiable": self.verifiable}


class MemoryBackend:
    def __init__(self) -> None:
        self._rows: Dict[str, Grounding] = {}

    def put(self, grounding: Grounding) -> Grounding:
        self._rows[grounding.claim_id] = grounding
        return grounding

    def get(self, claim_id: str) -> Grounding | None:
        return self._rows.get(claim_id)

    def all(self) -> List[Dict[str, Any]]:
        return [row.as_dict() for row in sorted(self._rows.values(),
                                                key=lambda item: item.claim_id)]
