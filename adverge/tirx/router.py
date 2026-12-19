"""TIRX routing (Part 251).

Maps a tool name to its handler. An unknown tool is refused with the available
names; the router never falls back to a default handler.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Iterable, List, Mapping


class ToolRouter:
    def __init__(self) -> None:
        self._tools: Dict[str, Callable[..., Any]] = {}

    def register(self, name: str, handler: Callable[..., Any]) -> None:
        if not name.strip() or not callable(handler):
            raise ValueError("a tool needs a name and a callable")
        if name in self._tools:
            raise ValueError("tool already registered: %s" % name)
        self._tools[name] = handler

    def dispatch(self, name: str, **kwargs: Any) -> Dict[str, Any]:
        handler = self._tools.get(name)
        if handler is None:
            return {"ok": False, "error": "unknown tool: %s" % name,
                    "available": sorted(self._tools)}
        try:
            return {"ok": True, "value": handler(**kwargs), "error": ""}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc),
                    "available": sorted(self._tools)}

    def names(self) -> List[str]:
        return sorted(self._tools)
