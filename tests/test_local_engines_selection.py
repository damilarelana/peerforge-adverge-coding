"""Coding's local engine discovery and the shared engine/model selection."""
from __future__ import annotations

def _repo_root():
    """The application root: the directory that holds the suite and the code.

    Before the four-root move the checkout root and the application root were the
    same directory, so a module could name either and stay correct. They are now
    different: this returns `development/code`, which is where `adverge/`, `gui/`,
    `scripts/` and `tests/` live. A path that belongs to the repository root
    (`design/`, `.github/`, `README.md`, `releases/`) resolves through `CHECKOUT`.
    """
    _Path = __import__("pathlib").Path
    _file = _Path(__file__).resolve()
    for _candidate in _file.parents:
        if (_candidate / "pytest.ini").is_file() and (_candidate / "tests").is_dir():
            return _candidate
    return _file.parents[1]



import asyncio
import json
from pathlib import Path

ROOT = _repo_root()


def test_discovery_is_the_runnable_engines():
    from adverge.routing import local_discovery

    assert [row["engine"] for row in local_discovery.ENGINE_TARGETS] == [
        "ollama", "llamacpp", "vllm", "magnitude", "strata"]
    source = (ROOT / "adverge/routing/local_discovery.py").read_text()
    assert "lmstudio" not in source
    report = local_discovery.discover(timeout=0.2)
    assert set(report) == {"engines", "scanned_at"}
    for row in report["engines"]:
        assert row["telemetry"]["available"] is False


def test_the_catalog_ships_the_local_presets():
    from adverge.routing import provider_catalog

    rows = {row["id"]: row for row in provider_catalog.catalog_rows()}
    assert rows["ollama"]["local"] is True
    assert rows["llamacpp"]["base_url"] == "http://127.0.0.1:8081/v1"
    assert rows["vllm"]["base_url"] == "http://127.0.0.1:8000/v1"
    assert rows["strata"]["base_url"] == "http://127.0.0.1:8080/v1"
    assert "lmstudio" not in rows


class _Request:
    def __init__(self, body):
        self._body = body

    async def json(self):
        return self._body


def test_the_backend_routes_read_and_write_the_shared_selection(tmp_path, monkeypatch):
    from gui.backend import main

    state = tmp_path / "local-engines.json"
    monkeypatch.setenv("PEERFORGE_LOCAL_ENGINES", str(state))
    report = asyncio.run(main.local_engines())
    assert [row["engine"] for row in report["engines"]] == [
        "ollama", "llamacpp", "vllm", "magnitude", "strata"]
    assert "selection" in report

    saved = asyncio.run(main.use_local_engine(_Request({
        "engine": "llama.cpp", "model": "local",
        "base_url": "http://127.0.0.1:8081"})))
    assert saved["ok"] is True
    assert saved["active"]["engine"] == "llamacpp"
    assert json.loads(state.read_text())["active"]["model"] == "local"


def test_the_providers_surface_has_the_local_engines_region():
    source = (ROOT / "gui/frontend/components/pf-providers.js").read_text()
    for token in ("localEnginesRegion", "LOCAL ENGINES", "Workflow uses",
                  "/settings/providers/local-engines",
                  "/settings/providers/local-engines/use",
                  "pf-provider-local__row"):
        assert token in source, token
    css = (ROOT / "gui/frontend/shell/shell.css").read_text()
    assert ".pf-provider-local" in css


def test_the_shared_selector_is_shipped_with_the_repo():
    script = ROOT / "scripts/local_engine_selection.py"
    assert script.is_file()
    assert "PEERFORGE_LOCAL_ENGINES" in script.read_text()
