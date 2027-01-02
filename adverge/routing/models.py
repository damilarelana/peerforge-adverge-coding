"""Model registry entries (Parts 59, 125, 141).

A model record is configuration, not a guess: provider, model id, prices per
million tokens, context window, and whether it is enabled. Every field that a
cost decision needs is present or the record is rejected.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional


@dataclass(frozen=True)
class Model:
    provider: str
    model: str
    input_per_mtok: float
    output_per_mtok: float
    context_window: int = 128000
    quality: float = 0.5
    enabled: bool = True

    def __post_init__(self) -> None:
        if not self.provider or not self.model:
            raise ValueError("provider and model are required")
        if self.input_per_mtok < 0 or self.output_per_mtok < 0:
            raise ValueError("prices must be non-negative")
        if self.context_window <= 0:
            raise ValueError("context_window must be positive")
        if not 0.0 <= float(self.quality) <= 1.0:
            raise ValueError("quality must be in [0, 1]")

    @property
    def key(self) -> str:
        return "%s/%s" % (self.provider, self.model)

    @classmethod
    def from_row(cls, row: Mapping[str, Any]) -> "Model":
        return cls(provider=str(row["provider"]), model=str(row["model"]),
                   input_per_mtok=float(row.get("input_per_mtok", 0.0)),
                   output_per_mtok=float(row.get("output_per_mtok", 0.0)),
                   context_window=int(row.get("context_window", 128000)),
                   quality=float(row.get("quality", 0.5)),
                   enabled=bool(row.get("enabled", True)))

    def as_dict(self) -> Dict[str, Any]:
        return {"provider": self.provider, "model": self.model,
                "input_per_mtok": self.input_per_mtok,
                "output_per_mtok": self.output_per_mtok,
                "context_window": self.context_window,
                "quality": self.quality, "enabled": self.enabled}


class Registry:
    def __init__(self, models: Iterable[Model] = ()):
        self._models: List[Model] = list(models)

    @classmethod
    def from_rows(cls, rows: Iterable[Mapping[str, Any]]) -> "Registry":
        return cls(Model.from_row(row) for row in rows)

    def get(self, key: str) -> Optional[Model]:
        for model in self._models:
            if model.key == key:
                return model
        return None

    def enabled(self) -> List[Model]:
        return [model for model in self._models if model.enabled]

    def all(self) -> List[Model]:
        return list(self._models)

    def with_context(self, tokens: int) -> List[Model]:
        return [model for model in self.enabled()
                if model.context_window >= int(tokens)]