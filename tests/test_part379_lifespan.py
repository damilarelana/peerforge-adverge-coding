"""Part 379 — the service's lifetime is a lifespan, not deprecated events.

FastAPI deprecated ``@app.on_event`` startup/shutdown handlers. ``gui.backend.main``
now passes one ``@asynccontextmanager`` to ``FastAPI(lifespan=...)``: startup
still warms the clock, the API key and the durable queue (in that order, and the
local key hint is still printed); shutdown still closes that queue once and drops
the handle so the next startup rebuilds it. Routes are untouched — this file only
pins the lifecycle migration.
"""
from __future__ import annotations

import re
from contextlib import AbstractAsyncContextManager
from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from gui.backend import main as service  # noqa: E402

MAIN_PY = Path(service.__file__)


class _FakeQueue:
    """Records the two calls the lifespan owns; no sqlite, no worker threads."""

    def __init__(self) -> None:
        self.recover_calls = 0
        self.close_calls = 0

    def recover(self) -> None:
        self.recover_calls += 1

    def close(self) -> None:
        self.close_calls += 1

    def depth(self) -> int:
        return 0


def _references(function, target):
    """FastAPI wraps the supplied lifespan in a merge context; find it inside."""
    seen = set()
    stack = [function]
    while stack:
        current = stack.pop()
        if current is target:
            return True
        if id(current) in seen:
            continue
        seen.add(id(current))
        wrapped = getattr(current, "__wrapped__", None)
        if wrapped is not None:
            stack.append(wrapped)
        for cell in (getattr(current, "__closure__", None) or ()):
            try:
                value = cell.cell_contents
            except ValueError:
                continue
            if callable(value):
                stack.append(value)
    return False


def test_app_is_built_with_a_lifespan_not_deprecated_events():
    router = service.app.router
    # The context manager was passed at construction (FastAPI wraps it in a
    # merge context, so follow the closure to the supplied lifespan).
    assert _references(router.lifespan_context, service.lifespan)
    # ...and it really is an async context manager, not the default no-op.
    assert isinstance(service.lifespan(service.app), AbstractAsyncContextManager)
    # The deprecated event hooks are gone, so no deprecation warning is emitted.
    assert router.on_startup == []
    assert router.on_shutdown == []
    source = MAIN_PY.read_text(encoding="utf-8")
    assert re.search(r"^\s*@app\.on_event\(", source, re.MULTILINE) is None


def test_lifespan_shutdown_closes_the_queue(monkeypatch):
    monkeypatch.setenv("ADVERGE_API_KEY", "lifespan-test-key")
    fake = _FakeQueue()
    service.app.state.queue = fake
    service.app.state.started = 0.0
    with TestClient(service.app) as client:
        # Startup ran: clock and key refreshed, the queue recovered exactly once.
        assert service.app.state.started > 0.0
        assert service.app.state.key == "lifespan-test-key"
        assert fake.recover_calls == 1
        assert fake.close_calls == 0
        assert service.app.state.queue is fake
        assert client.get("/api/v3/health").status_code == 200
    # Leaving TestClient runs shutdown: closed once, handle dropped.
    assert fake.close_calls == 1
    assert service.app.state.queue is None
