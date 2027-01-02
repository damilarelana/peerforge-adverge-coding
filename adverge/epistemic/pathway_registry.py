"""Epistemic pathways (Part 333).

Registers named reasoning pathways with their prerequisites. A pathway whose
prerequisite is missing cannot be selected; the gap is named.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Set


@dataclass
class Pathway:
    name: str
    requires: Set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("pathway name is required")


class Registry:
    def __init__(self) -> None:
        self._rows: Dict[str, Pathway] = {}

    def add(self, pathway: Pathway) -> Pathway:
        if pathway.name in self._rows:
            raise ValueError("pathway already registered: %s" % pathway.name)
        self._rows[pathway.name] = pathway
        return pathway

    def selectable(self, available: Set[str]) -> Dict[str, Any]:
        ready = sorted(name for name, row in self._rows.items()
                       if row.requires <= set(available))
        blocked = {name: sorted(row.requires - set(available))
                   for name, row in self._rows.items()
                   if not row.requires <= set(available)}
        return {"ready": ready, "blocked": dict(sorted(blocked.items()))}
