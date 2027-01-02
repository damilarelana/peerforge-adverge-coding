"""ML provenance (Part 122).

Records a model's origin, version, and training data hash. A record without any
of them is refused.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass(frozen=True)
class Provenance:
    name: str
    version: str
    data_hash: str

    def __post_init__(self) -> None:
        if not all(str(value).strip() for value in (self.name, self.version,
                                                    self.data_hash)):
            raise ValueError("name, version, and data_hash are required")

    def as_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "version": self.version,
                "data_hash": self.data_hash}
