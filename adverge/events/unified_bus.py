"""Unified bus (Part 317).

Routes an event to a typed subscriber set based on its kind. A kind with no
subscriber is dropped and counted, not invented into a default channel.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List


class UnifiedBus:
    def __init__(self) -> None:
        self._by_kind: Dict[str, List[Callable[[Dict[str, Any]], Any]]] = {}
        self.dropped = 0

    def on(self, kind: str, handler: Callable[[Dict[str, Any]], Any]) -> None:
        if not kind.strip() or not callable(handler):
            raise ValueError("kind and handler are required")
        self._by_kind.setdefault(kind, []).append(handler)

    def emit(self, event: Dict[str, Any]) -> Dict[str, Any]:
        kind = str(event.get("kind", ""))
        handlers = self._by_kind.get(kind, [])
        if not handlers:
            self.dropped += 1
            return {"delivered": 0, "dropped": True}
        for handler in handlers:
            try:
                handler(event)
            except Exception:
                continue
        return {"delivered": len(handlers), "dropped": False}
