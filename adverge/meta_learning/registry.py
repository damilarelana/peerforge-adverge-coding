"""Meta-learning registry (Part 43).

Registers learned rules with a scope and refuses duplicates. An unknown scope on
lookup returns nothing, never a global default.
"""
from __future__ import annotations

from typing import Any, Dict, List


class Registry:
    def __init__(self) -> None:
        self._rows: Dict[str, Dict[str, Any]] = {}

    def add(self, name: str, rule: str, *, scope: str = "global") -> Dict[str, Any]:
        if not name.strip() or not rule.strip():
            raise ValueError("name and rule are required")
        if name in self._rows:
            raise ValueError("rule already registered: %s" % name)
        self._rows[name] = {"name": name, "rule": rule, "scope": scope}
        return self._rows[name]

    def for_scope(self, scope: str) -> List[Dict[str, Any]]:
        return [row for row in self._rows.values() if row["scope"] == scope]
