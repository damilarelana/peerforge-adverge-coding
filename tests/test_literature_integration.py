"""Coding integration: CLI subcommand, API route table and shared web handlers."""
from __future__ import annotations

import os

from adverge import cli
from adverge.literature import web as litweb


def test_cli_exposes_literature_subcommand():
    parser = cli.build_parser()
    assert "literature" in parser.format_help()


def test_fastapi_literature_routes_are_registered():
    os.environ.setdefault("ADVERGE_API_KEY", "test-key")
    from gui.backend import main

    paths = {getattr(route, "path", "") for route in main.app.routes}
    for expected in (
        "/api/v3/literature/status",
        "/api/v3/literature/citations/list",
        "/api/v3/literature/citations/check",
        "/api/v3/literature/citations/get",
        "/api/v3/literature/datasets/list",
        "/api/v3/literature/datasets/curate",
        "/api/v3/literature/datasets/get",
    ):
        assert expected in paths


def test_shared_status_handler_reports_service(tmp_path, monkeypatch):
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path))
    status, payload = litweb.handle_request("GET", "/api/v3/literature/status")
    assert status == 200
    assert payload["service"] == "literature"
    assert payload["root"] == str(tmp_path / "literature")
    assert payload["citations"] == 0 and payload["datasets"] == 0


def test_literature_default_root_uses_coding_user_state_not_shared_store(tmp_path, monkeypatch):
    for name in ("PF_LITERATURE_ROOT", "ADVERGE_STATE_DIR", "XDG_CONFIG_HOME"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    from adverge.literature import store
    assert store.literature_root() == tmp_path / "peerforge-adverge-coding" / "literature"
