"""Designer/owner workspace binding contract tests.

Covers the shared contract: config schema/mode/atomic 0600 write, marker
validation, explicit errors with no silent fallback, precedence, guard rules,
CLI one-shot wiring, FastAPI routes, curated-write routing and setup-note
resolver facts.
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import os
import stat
from pathlib import Path

import pytest

from adverge import workspace

ROOT = Path(__file__).resolve().parents[1]
CHECKOUT = ROOT.parents[1]
GATE = ROOT / "scripts" / "check_tracked_data.py"
SETUP_NOTES = ROOT / "scripts" / "setup_notes.py"


def _make_workspace(base: Path, name: str = "work") -> Path:
    work = base / name
    work.mkdir(parents=True, exist_ok=True)
    (work / workspace.MARKER_NAME).write_text(
        '{"schema":"peerforge-workspace/1"}\n', encoding="utf-8")
    return work


def _load_script(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_marker_is_present_in_the_checkout_and_gitignore_tracks_only_it():
    marker = CHECKOUT / "design" / "data" / "work" / workspace.MARKER_NAME
    assert marker.is_file()
    assert json.loads(marker.read_text(encoding="utf-8"))["schema"] == workspace.SCHEMA
    ignored = (CHECKOUT / ".gitignore").read_text(encoding="utf-8")
    assert "design/data/work/*" in ignored
    assert "!design/data/work/.peerforge-workspace.json" in ignored


@pytest.mark.parametrize("candidate,needle", [
    ("relative/work", "must be absolute"),
    ("/definitely/missing/peerforge-work", "does not exist"),
])
def test_validate_workspace_path_names_the_path_and_reason(candidate, needle):
    with pytest.raises(workspace.WorkspaceError) as excinfo:
        workspace.validate_workspace_path(candidate)
    assert candidate in str(excinfo.value)
    assert needle in str(excinfo.value)


def test_validate_workspace_path_requires_directory_marker_and_writable(tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    with pytest.raises(workspace.WorkspaceError) as excinfo:
        workspace.validate_workspace_path(plain)
    assert str(plain) in str(excinfo.value)
    assert "marker" in str(excinfo.value)

    file_path = tmp_path / "not-a-dir"
    file_path.write_text("x", encoding="utf-8")
    with pytest.raises(workspace.WorkspaceError) as excinfo:
        workspace.validate_workspace_path(file_path)
    assert str(file_path) in str(excinfo.value)
    assert "not a directory" in str(excinfo.value)

    work = _make_workspace(tmp_path)
    os.chmod(work, 0o555)
    try:
        if os.access(work, os.W_OK):
            pytest.skip("filesystem ignores directory permissions (running as root?)")
        with pytest.raises(workspace.WorkspaceError) as excinfo:
            workspace.validate_workspace_path(work)
        assert str(work) in str(excinfo.value)
        assert "not writable" in str(excinfo.value)
    finally:
        os.chmod(work, 0o755)


def test_config_path_follows_xdg_config_home(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    assert workspace.workspace_config_path() == (
        tmp_path / "config" / "peerforge" / "workspace.json")
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    assert workspace.workspace_config_path() == (
        tmp_path / "home" / ".config" / "peerforge" / "workspace.json")


def test_write_open_and_switch_are_atomic_0600_and_keep_corpus(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    work = _make_workspace(tmp_path)
    corpus = work / "sources"
    corpus.mkdir()
    (corpus / "index.jsonl").write_text('{"id":"s1"}\n', encoding="utf-8")

    payload = workspace.open_design_workspace(str(work))
    config = workspace.workspace_config_path()
    assert config.is_file()
    assert stat.S_IMODE(config.stat().st_mode) == 0o600
    assert sorted(path.name for path in config.parent.iterdir()) == ["workspace.json"]
    stored = json.loads(config.read_text(encoding="utf-8"))
    assert stored == payload
    assert stored["schema"] == "peerforge-workspace/1"
    assert stored["mode"] == "design"
    assert stored["design_workspace"] == str(work)
    dt.datetime.fromisoformat(stored["updated_at"].replace("Z", "+00:00"))
    assert sorted(stored) == ["design_workspace", "mode", "schema", "updated_at"]

    user = workspace.switch_to_user()
    assert user["mode"] == "user"
    assert user["design_workspace"] == ""
    assert stat.S_IMODE(config.stat().st_mode) == 0o600
    assert sorted(path.name for path in config.parent.iterdir()) == ["workspace.json"]
    assert (corpus / "index.jsonl").read_text(encoding="utf-8") == '{"id":"s1"}\n'

    with pytest.raises(workspace.WorkspaceError):
        workspace.write_config("admin", config_file=config)


def test_config_validation_rejects_bad_schema_mode_and_relative_path(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    config = workspace.workspace_config_path()
    config.parent.mkdir(parents=True)

    for payload, needle in (
        ({"schema": "other/1", "mode": "user"}, "unsupported schema"),
        ({"schema": workspace.SCHEMA, "mode": "admin"}, "invalid mode"),
        ({"schema": workspace.SCHEMA, "mode": "design",
          "design_workspace": "relative/work"}, "must be absolute"),
    ):
        config.write_text(json.dumps(payload), encoding="utf-8")
        with pytest.raises(workspace.WorkspaceError) as excinfo:
            workspace.load_config()
        assert needle in str(excinfo.value)
        assert str(config) in str(excinfo.value)


def test_precedence_cli_over_config_design_over_user_and_no_fallback(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    work1 = _make_workspace(tmp_path, "work1")
    work2 = _make_workspace(tmp_path, "work2")

    default = workspace.resolve_workspace()
    assert default.mode == "user" and default.source == "default"
    assert default.design_workspace is None

    workspace.open_design_workspace(str(work1))
    configured = workspace.resolve_workspace()
    assert configured.mode == "design" and configured.source == "config"
    assert configured.design_workspace == work1

    cli = workspace.resolve_workspace(str(work2))
    assert cli.mode == "design" and cli.source == "cli"
    assert cli.design_workspace == work2
    # One-shot: the stored config still names work1.
    assert workspace.load_config()["design_workspace"] == str(work1)

    env = workspace.resolve_workspace(
        env={workspace.WORKSPACE_ENV: str(work2)})
    assert env.mode == "design" and env.source == "cli"
    assert env.design_workspace == work2

    workspace.switch_to_user()
    user = workspace.resolve_workspace()
    assert user.mode == "user" and user.source == "config"
    assert user.design_workspace is None

    # A configured design path that disappeared must error, never fall back.
    config = workspace.workspace_config_path()
    missing = tmp_path / "gone" / "work"
    config.write_text(json.dumps({
        "schema": workspace.SCHEMA, "mode": "design",
        "design_workspace": str(missing),
    }), encoding="utf-8")
    with pytest.raises(workspace.WorkspaceError) as excinfo:
        workspace.resolve_workspace()
    assert str(missing) in str(excinfo.value)


def test_guard_allows_only_the_marker_and_refuses_private_contents():
    gate = _load_script(GATE, "check_tracked_data_wb")
    assert gate.scan_path("design/data/work/.peerforge-workspace.json") == []
    assert gate.scan_path(
        "development/code/design/data/work/.peerforge-workspace.json") == []
    for private in (
        "design/data/work/sources/index.jsonl",
        "design/data/work/README.md",
        "design/data/work/uploads/private.txt",
        "development/code/design/data/work/sources/blob.txt",
    ):
        findings = gate.scan_path(private)
        assert findings, private
        assert "design workspace" in findings[0]
    assert gate.scan_path("development/code/local/state.json")


def test_cli_workspace_is_validated_one_shot_and_sent_in_run_request(
        monkeypatch, tmp_path, capsys):
    from adverge import cli

    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    work = _make_workspace(tmp_path)
    captured = {}

    def fake_post(endpoint, payload=None):
        captured["endpoint"] = endpoint
        captured["payload"] = payload
        return {"task_id": "t-ws"}

    monkeypatch.setattr(cli, "api_post", fake_post)
    assert cli.main(["run", "task", "--workspace", str(work)]) == 0
    assert captured["endpoint"] == "/run"
    assert captured["payload"]["workspace"] == str(work)
    assert captured["payload"]["session_config"]["workspace"] == str(work)
    assert not workspace.workspace_config_path().exists()

    captured.clear()
    assert cli.main(["--workspace", str(work), "run", "task"]) == 0
    assert captured["payload"]["workspace"] == str(work)
    assert not workspace.workspace_config_path().exists()

    # Parser accepts the flag on either side of the subcommand.
    parser = cli.build_parser()
    assert parser.parse_args(["run", "task", "--workspace", str(work)]).workspace == str(work)
    assert parser.parse_args(["--workspace", str(work), "run", "task"]).workspace == str(work)

    missing = tmp_path / "missing-work"
    captured.clear()
    assert cli.main(["--workspace", str(missing), "run", "task"]) == 2
    err = capsys.readouterr().err
    assert str(missing) in err
    assert captured == {}
    assert not workspace.workspace_config_path().exists()


fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from gui.backend import main as service  # noqa: E402

KEY = {"Authorization": "Bearer test-key"}


@pytest.fixture()
def api_client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADVERGE_API_KEY", "test-key")
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.delenv("ADVERGE_SOURCES_DIR", raising=False)
    monkeypatch.delenv("ADVERGE_WORKSPACE", raising=False)
    user_sources = tmp_path / "user-sources"
    monkeypatch.setattr(service, "_user_sources_root", lambda: user_sources)
    service.IDEMPOTENCY.clear()
    with TestClient(service.app) as client:
        yield client, tmp_path, user_sources


def test_workspace_api_open_switch_and_curated_source_routing(api_client):
    client, tmp_path, user_sources = api_client
    work = _make_workspace(tmp_path)

    current = client.get("/api/v3/workspace")
    assert current.status_code == 200
    assert current.json()["mode"] == "user"
    assert current.json()["source"] == "default"

    bad = tmp_path / "missing"
    refused = client.post("/api/v3/workspace/open", json={"path": str(bad)}, headers=KEY)
    assert refused.status_code == 422
    assert str(bad) in refused.text

    opened = client.post("/api/v3/workspace/open", json={"path": str(work)}, headers=KEY)
    assert opened.status_code == 200, opened.text
    data = opened.json()
    assert data["mode"] == "design"
    assert data["design_workspace"] == str(work)
    assert data["active_path"] == str(work)
    config = workspace.workspace_config_path()
    assert stat.S_IMODE(config.stat().st_mode) == 0o600

    created = client.post("/api/v3/sources/text", json={
        "title": "Design reference", "body": "def design_helper():\n    return 1\n",
    }, headers=KEY)
    assert created.status_code == 200, created.text
    assert (work / "sources" / "index.jsonl").is_file()
    assert not (user_sources / "index.jsonl").exists()
    listed = client.get("/api/v3/sources").json()
    assert listed["total"] == 1

    switched = client.post("/api/v3/workspace/user", headers=KEY)
    assert switched.status_code == 200
    assert switched.json()["mode"] == "user"
    assert workspace.load_config()["mode"] == "user"
    assert (work / "sources" / "index.jsonl").is_file()

    created_user = client.post("/api/v3/sources/text", json={
        "title": "User reference", "body": "def user_helper():\n    return 2\n",
    }, headers=KEY)
    assert created_user.status_code == 200
    assert (user_sources / "index.jsonl").is_file()
    assert "Design reference" not in (user_sources / "index.jsonl").read_text(
        encoding="utf-8")

    # CLI/API one-shot workspace header beats the stored config and is not persisted.
    work2 = _make_workspace(tmp_path, "work2")
    one_shot = client.post("/api/v3/sources/text", json={
        "title": "One shot reference", "body": "def one_shot():\n    return 3\n",
    }, headers={**KEY, "X-PeerForge-Workspace": str(work2)})
    assert one_shot.status_code == 200
    assert (work2 / "sources" / "index.jsonl").is_file()
    assert workspace.load_config()["mode"] == "user"


def test_workspace_runtime_state_stays_outside_design_workspace(api_client):
    client, tmp_path, _user_sources = api_client
    work = _make_workspace(tmp_path)
    assert client.post("/api/v3/workspace/open", json={"path": str(work)},
                       headers=KEY).status_code == 200
    prefs = client.patch("/api/v3/config", json={
        "patch": {"ui": {"event_page_size": 123}}}, headers=KEY)
    assert prefs.status_code == 200
    saved = prefs.json()["store"]
    assert str(tmp_path / "state") in saved
    assert str(work) not in saved
    # Provider state and execution state remain under ADVERGE_STATE_DIR.
    provider = client.post("/api/v3/settings/providers", json={
        "id": "ws-provider", "provider": "openrouter",
        "display_name": "Workspace test", "base_url": "https://example.org/v1",
        "api_protocol": "openai-chat",
        "models": [{"id": "tiny", "name": "Tiny"}],
        "api_key_env": "ADVERGE_TEST_KEY_UNSET",
    }, headers=KEY)
    assert provider.status_code == 200
    assert (tmp_path / "state" / "provider_records.json").is_file()
    assert not (work / "provider_records.json").exists()


def test_setup_notes_facts_match_live_resolvers(monkeypatch, tmp_path):
    notes = _load_script(SETUP_NOTES, "setup_notes_wb")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    text = notes.render()
    assert workspace.workspace_config_path() == (
        tmp_path / "config" / "peerforge" / "workspace.json")
    assert workspace.default_user_state_root() == (
        tmp_path / "state" / "peerforge-adverge-coding")
    for needle in (
        "$ADVERGE_STATE_DIR",
        "${XDG_STATE_HOME:-~/.local/state}/peerforge-adverge-coding",
        "/var/lib/peerforge-adverge-coding",
        "--workspace PATH",
        "$ADVERGE_SOURCES_DIR",
    ):
        assert needle in text, needle
    for leaked in (
        "${XDG_CONFIG_HOME:-~/.config}/peerforge/workspace.json",
        "peerforge-workspace/1",
        "design/data/work",
        ".peerforge-workspace.json",
        "development/code",
    ):
        assert leaked not in text, leaked
    tracked = (ROOT / "docs" / "setup-notes.md").read_text(encoding="utf-8")
    assert tracked == text
