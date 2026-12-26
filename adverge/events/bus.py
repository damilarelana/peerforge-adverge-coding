"""Event bus (Part 165, Part 317).

Synchronous subscribe/publish with bounded history. A handler that raises does
not stop the remaining handlers; the error is recorded.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List


class Bus:
    def __init__(self, *, history: int = 100):
        if history < 1:
            raise ValueError("history must be >= 1")
        self.history = history
        self._handlers: List[Callable[[Dict[str, Any]], None]] = []
        self._events: List[Dict[str, Any]] = []
        self.errors: List[str] = []

    def subscribe(self, handler: Callable[[Dict[str, Any]], None]) -> None:
        if not callable(handler):
            raise ValueError("handler must be callable")
        self._handlers.append(handler)

    def publish(self, event: Dict[str, Any]) -> Dict[str, Any]:
        if "kind" not in event:
            raise ValueError("an event needs a kind")
        self._events.append(dict(event))
        self._events = self._events[-self.history:]
        delivered = 0
        for handler in self._handlers:
            try:
                handler(event)
                delivered += 1
            except Exception as exc:
                self.errors.append("%s: %s" % (type(exc).__name__, exc))
        return {"delivered": delivered, "errors": len(self.errors)}

    def replay(self) -> List[Dict[str, Any]]:
        return list(self._events)
