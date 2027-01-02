"""Local model registry (Part 215).

Registers local models with their paths and refuses duplicates. A model whose
path does not exist is `unavailable`, not silently usable.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List


@dataclass
class LocalModel:
    name: str
    path: Path

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("name is required")


class ModelManager:
    def __init__(self) -> None:
        self._models: Dict[str, LocalModel] = {}

    def add(self, model: LocalModel) -> LocalModel:
        if model.name in self._models:
            raise ValueError("model already registered: %s" % model.name)
        self._models[model.name] = model
        return model

    def status(self, name: str) -> Dict[str, Any]:
        model = self._models.get(name)
        if model is None:
            return {"known": False, "available": False}
        return {"known": True, "available": model.path.exists(),
                "path": str(model.path)}
