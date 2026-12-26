"""P2/P3 — the OpenAI-compatible shim and the Connections page.

The shim is a direct model call, not an AC run. These tests pin the envelope,
the model resolution, the auth requirement and the one read behind /connections.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from gui.backend import main as service  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
KEY = {"Authorization": "Bearer test-key"}

RECORDS = [
    {
        "id": "local",
        "display_name": "Local",
        "base_url": "http://127.0.0.1:11434/v1",
        "api_protocol": "openai-chat",
        "api_key_env": "",
        "model": "qwen3.5-2b",
        "models": [{"id": "qwen3.5-2b"}, {"id": "qwen3.5-4b"}],
    },
    {
        "id": "cloud",
        "display_name": "Cloud",
        "base_url": "https://api.example.test/v1",
        "api_protocol": "openai-chat",
        "api_key_env": "EXAMPLE_KEY",
        "model": "cloud-large",
        "models": [{"id": "cloud-large"}],
    },
]


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADVERGE_API_KEY", "test-key")
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "ledger"))
    monkeypatch.setattr(service, "_provider_rows", lambda: [dict(row) for row in RECORDS])
    with TestClient(service.app) as test:
        yield test


def test_models_are_openai_rows(client):
    response = client.get("/api/v3/models")
    assert response.status_code == 200
    payload = response.json()
    assert payload["object"] == "list"
    assert [row["id"] for row in payload["data"]] == [
        "qwen3.5-2b", "qwen3.5-4b", "cloud-large"]
    assert payload["data"][0]["owned_by"] == "local"


def test_chat_completion_builds_the_openai_envelope(client, monkeypatch):
    seen = {}

    def fake_complete(record, prompt, **kwargs):
        seen.update({"record": record, "prompt": prompt, **kwargs})
        return {"text": "four", "model": "qwen3.5-2b", "finish_reason": "stop",
                "usage": {"prompt_tokens": 3, "completion_tokens": 1,
                          "total_tokens": 4}}

    import adverge.inference.chat as seam
    monkeypatch.setattr(seam, "complete", fake_complete)
    response = client.post("/api/v3/chat/completions", headers=KEY, json={
        "model": "qwen3.5-2b",
        "messages": [
            {"role": "system", "content": "Be terse."},
            {"role": "user", "content": "What is 2+2?"},
        ],
        "max_tokens": 8,
        "temperature": 0.0,
    })
    assert response.status_code == 200
    payload = response.json()
    assert payload["object"] == "chat.completion"
    assert payload["choices"][0]["message"] == {"role": "assistant", "content": "four"}
    assert payload["usage"]["total_tokens"] == 4
    assert seen["record"]["id"] == "local"
    assert seen["system"] == "Be terse."
    assert seen["prompt"] == "What is 2+2?"


def test_chat_completion_requires_the_key(client):
    response = client.post("/api/v3/chat/completions", json={
        "model": "qwen3.5-2b",
        "messages": [{"role": "user", "content": "hi"}],
    })
    assert response.status_code == 401


def test_input_output_usage_is_normalised(client, monkeypatch):
    import adverge.inference.chat as seam

    def fake_complete(record, prompt, **kwargs):
        return {"text": "hi", "model": "qwen3.5-2b",
                "usage": {"input_tokens": 3, "output_tokens": 1}}

    monkeypatch.setattr(seam, "complete", fake_complete)
    response = client.post("/api/v3/chat/completions", headers=KEY, json={
        "model": "qwen3.5-2b",
        "messages": [{"role": "user", "content": "hi"}],
    })
    assert response.status_code == 200
    assert response.json()["usage"] == {
        "prompt_tokens": 3, "completion_tokens": 1, "total_tokens": 4}


def test_unknown_model_is_a_404(client):
    response = client.post("/api/v3/chat/completions", headers=KEY, json={
        "model": "not-there",
        "messages": [{"role": "user", "content": "hi"}],
    })
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "model_not_found"


def test_the_run_contract_is_one_document(client):
    response = client.get("/api/v3/run-contract")
    assert response.status_code == 200
    body = response.json()
    assert body["schema"] == "peerforge-run-contract/1"
    assert "completed" in body["terminal"]
    assert "running" in body["active"]
    assert "running" in body["cancellable"]


def test_connections_read_has_no_key_value(client, monkeypatch):
    async def fake_agents():
        return {"agents": [{
            "id": "pi", "harness": "pi", "command": "pi run",
            "provider_id": "local", "model_id": "qwen3.5-2b",
            "key_state": "present", "schedulable": True, "status": "routable",
        }]}
    monkeypatch.setattr(service, "get_agents", fake_agents)
    response = client.get("/api/v3/connections")
    assert response.status_code == 200
    payload = response.json()
    assert payload["shim"]["chat"] == "/api/v3/chat/completions"
    assert payload["harnesses"][0]["command"] == "pi run"
    assert payload["harnesses"][0]["key_present"] is True
    assert payload["hardware"]["available"] is True
    assert payload["hardware"]["unit"] == "output-token"
    assert len(payload["hardware"]["rows"]) == 6
    assert "low-budget-high-performance" in payload["hardware"]["rows"][0]["source"]
    assert "api_key" not in json.dumps(payload["hardware"]).lower()


def test_settings_surface_hosts_the_connections_panel():
    source = (ROOT / "gui/frontend/surfaces/surface-settings.js").read_text(encoding="utf-8")
    assert "function connectionsSection()" in source
    assert "/api/v3/connections" in source
    assert "connectionsSection(), body" in source
    assert "Hardware envelope" in source
    assert "data.hardware" in source
    assert "does not change this run" in source
