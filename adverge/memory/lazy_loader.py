"""Lazy resource loading (Part 37).

A loader is called at most once per key, and only when the key is requested.
A failing loader raises and is not cached, so a transient failure can be
retried; a successful load is stable for the life of the loader.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Iterable, List


class LazyLoader:
    def __init__(self, loaders: Dict[str, Callable[[], Any]] | None = None):
        self._loaders: Dict[str, Callable[[], Any]] = dict(loaders or {})
        self._loaded: Dict[str, Any] = {}
        self.calls = 0

    def register(self, name: str, loader: Callable[[], Any]) -> None:
        if name in self._loaders:
            raise ValueError("loader already registered: %s" % name)
        self._loaders[name] = loader

    def get(self, name: str) -> Any:
        if name in self._loaded:
            return self._loaded[name]
        loader = self._loaders.get(name)
        if loader is None:
            raise KeyError("no loader for %r" % name)
        self.calls += 1
        value = loader()
        self._loaded[name] = value
        return value

    def preload(self, names: Iterable[str]) -> Dict[str, Any]:
        return {name: self.get(name) for name in names}

    def loaded(self) -> List[str]:
        return sorted(self._loaded)

    def invalidate(self, name: str) -> bool:
        return self._loaded.pop(name, None) is not None