"""Agent state cache (Part 33).

Caches per-agent state keyed by agent id and version. A version change misses.
"""
from __future__ import annotations

from typing import Any, Dict


class AgentStateCache:
    def __init__(self) -> None:
        self._rows: Dict[str, Dict[str, Any]] = {}

    def put(self, agent: str, *, version: int, state: Any) -> None:
        self._rows[agent] = {"version": version, "state": state}

    def get(self, agent: str, *, version: int) -> Any:
        row = self._rows.get(agent)
        if row is None or row["version"] != version:
            return None
        return row["state"]
