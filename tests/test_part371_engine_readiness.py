"""The work surface names the variable an operator actually has to set.

Offline is one word for two states: no provider can answer (a key is missing),
or a provider is ready and the engine is still the offline one (the mode is
missing). Part 371 put the engine row on the submit checklist; this pins the
fact that feeds it, and that the read never carries a key value.
"""
from __future__ import annotations

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from gui.backend import main as service  # noqa: E402

KEY = {"Authorization": "Bearer test-key"}


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADVERGE_API_KEY", "test-key")
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "ledger"))
    monkeypatch.setenv("ADVERGE_SOURCES_DIR", str(tmp_path / "sources"))
    with TestClient(service.app) as test_client:
        yield test_client


def _rows(monkeypatch, rows):
    monkeypatch.setattr(service, "_provider_rows", lambda: list(rows))


def test_no_records_is_zero_ready_and_no_missing_names(monkeypatch):
    _rows(monkeypatch, [])
    assert service._provider_readiness() == {
        "ready": 0, "total": 0, "missing_keys": [], "unreadable": False}


def test_a_record_without_a_required_key_is_ready(monkeypatch):
    _rows(monkeypatch, [
        {"id": "local", "key_required": False, "key_state": "none", "api_key_env": ""},
    ])
    assert service._provider_readiness()["ready"] == 1


def test_a_record_with_a_present_key_is_ready(monkeypatch):
    _rows(monkeypatch, [
        {"id": "cloud", "key_required": True, "key_state": "present",
         "api_key_env": "CLOUD_KEY"},
    ])
    facts = service._provider_readiness()
    assert facts["ready"] == 1
    assert facts["missing_keys"] == []


def test_a_record_with_a_missing_key_names_its_environment_variable(monkeypatch):
    _rows(monkeypatch, [
        {"id": "cloud", "key_required": True, "key_state": "missing",
         "api_key_env": "CLOUD_KEY"},
    ])
    facts = service._provider_readiness()
    assert facts["ready"] == 0
    assert facts["missing_keys"] == ["CLOUD_KEY"]


def test_the_same_missing_variable_is_named_once(monkeypatch):
    _rows(monkeypatch, [
        {"id": "a", "key_required": True, "key_state": "missing", "api_key_env": "K"},
        {"id": "b", "key_required": True, "key_state": "missing", "api_key_env": "K"},
        {"id": "c", "key_required": True, "key_state": "missing", "api_key_env": ""},
    ])
    assert service._provider_readiness()["missing_keys"] == ["K"]


def test_an_unreadable_store_does_not_invent_readiness(monkeypatch):
    def boom():
        raise service.provider_store.RecordError("unreadable", code="config_unreadable")

    monkeypatch.setattr(service, "_provider_rows", boom)
    facts = service._provider_readiness()
    assert facts == {"ready": 0, "total": 0, "missing_keys": [],
                     "unreadable": True}


def test_the_agents_read_carries_readiness_and_no_key_value(client, monkeypatch):
    _rows(monkeypatch, [
        {"id": "local", "key_required": False, "key_state": "none",
         "api_key_env": "", "display_name": "Local",
         "base_url": "http://127.0.0.1:11434/v1"},
        {"id": "cloud", "key_required": True, "key_state": "missing",
         "api_key_env": "CLOUD_KEY", "display_name": "Cloud",
         "base_url": "https://api.example.test/v1"},
    ])
    payload = client.get("/api/v3/agents", headers=KEY).json()

    assert payload["providers"]["ready"] == 1
    assert payload["providers"]["total"] == 2
    assert payload["providers"]["missing_keys"] == ["CLOUD_KEY"]
    # The variable name is a presence fact; the secret is never serialised.
    assert "sk-" not in str(payload)


def test_the_work_surface_names_both_variables():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    source = (root / "gui/frontend/surfaces/surface-work.js").read_text(encoding="utf-8")

    # The original sentence stays, so the checklist still says what happens.
    assert "offline — no model is called" in source
    # ... and the two causes are distinguished, each naming its variable.
    assert "set ADVERGE_AGENT_MODE=http" in source
    assert "no provider key" in source
    assert "missing_keys" in source


def test_agent_mode_auto_uses_http_when_a_saved_provider_is_configured(
        monkeypatch, tmp_path):
    """Installed/service default: saved usable provider -> real transport.

    No ADVERGE_AGENT_MODE in the unit or environment, and offline otherwise.
    """
    from adverge.phases import agent_spawner
    from adverge.routing import provider_store
    from pathlib import Path

    monkeypatch.delenv("ADVERGE_AGENT_MODE", raising=False)
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "state"))
    assert agent_spawner.agent_mode() == "offline"
    provider_store.save_record({
        "id": "local-test", "provider": "local", "display_name": "Local test",
        "base_url": "http://127.0.0.1:11434/v1",
        "api_protocol": "openai-chat", "key_required": False,
        "models": [{"id": "tiny"}], "model": "tiny",
    })
    assert agent_spawner.agent_mode() == "http"
    monkeypatch.setenv("ADVERGE_AGENT_MODE", "offline")
    assert agent_spawner.agent_mode() == "offline"
    monkeypatch.setenv("ADVERGE_AGENT_MODE", "auto")
    assert agent_spawner.agent_mode() == "http"

    # Execution evidence: with the variable unset the spawn really takes the
    # HTTP branch rather than the offline prepared-text branch.
    monkeypatch.delenv("ADVERGE_AGENT_MODE", raising=False)
    calls = []

    def fake_live(agent, prompt, *, timeout, phase, task_id, task_dir):
        calls.append(agent.get("id"))
        return "live draft", 3, 5, []

    monkeypatch.setattr(agent_spawner, "_live_call", fake_live)
    result = agent_spawner.spawn_agent(
        {"id": "pi", "harness": "pi", "api_backend": "tiny",
         "api_base": "http://127.0.0.1:11434/v1", "key_required": False},
        "GENERATE", "write a function", workspace=tmp_path / "ws",
        task_id="agent-mode", task_dir=tmp_path / "task",
        allowed_roots=[tmp_path])
    assert result.ok and result.backend == "http"
    assert result.text == "live draft"
    assert calls == ["pi"]


def test_the_shipped_service_unit_selects_auto_agent_transport():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    for relative in ("deploy/peerforge.service",
                     "packaging/systemd/peerforge.service"):
        text = (root / relative).read_text(encoding="utf-8")
        assert "Environment=ADVERGE_AGENT_MODE=auto" in text, relative
        assert "Environment=ADVERGE_AGENT_MODE=http" not in text, relative
