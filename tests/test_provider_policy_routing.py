"""Prompt-understanding workflow record resolution.

The workflow model must resolve from the operator's saved provider record when
one exists, from the packaged policy defaults when the installed state
directory is empty, and from an explicit harness mapping when the operator has
bound one. With no usable record the workflow stage is skipped and the local
decision-model chain remains the fallback.
"""
from __future__ import annotations

import json
from pathlib import Path


def _repo_root() -> Path:
    _file = Path(__file__).resolve()
    for _candidate in _file.parents:
        if (_candidate / "pytest.ini").is_file() and (_candidate / "tests").is_dir():
            return _candidate
    return _file.parents[1]


ROOT = _repo_root()


def _write_records(state: Path, rows):
    state.mkdir(parents=True, exist_ok=True)
    (state / "provider_records.json").write_text(
        json.dumps({"version": 1, "providers": rows}), encoding="utf-8")


def test_a_saved_record_wins_over_the_policy_default(tmp_path, monkeypatch):
    from adverge.phases import decision_models as dm
    from adverge.routing import provider_store

    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "state"))
    _write_records(tmp_path / "state", [{
        "id": "saved-local",
        "provider": "ollama",
        "base_url": "http://127.0.0.1:11434",
        "model": "saved-model",
        "models": [{"id": "saved-model"}],
        "key_required": False,
    }])
    monkeypatch.setattr(provider_store, "policy_records", lambda: [{
        "id": "policy-local",
        "provider": "llamacpp",
        "base_url": "http://127.0.0.1:8081",
        "model": "policy-model",
        "models": [{"id": "policy-model"}],
        "key_required": False,
        "source": "policy",
    }])
    monkeypatch.setattr(provider_store, "resolve_agent_key", lambda record: "")
    monkeypatch.setattr(provider_store, "load_mappings", lambda **kwargs: {})
    monkeypatch.setattr(dm, "_policy_active_engine", lambda store: "policy-local")

    record, provider_id, model, key = dm._workflow_record({})
    assert record["id"] == "saved-local"
    assert provider_id == "saved-local"
    assert model == "saved-model"
    assert key == ""


def test_the_policy_default_routes_with_an_empty_state_directory(tmp_path, monkeypatch):
    from adverge.phases import decision_models as dm
    from adverge.routing import provider_store

    state = tmp_path / "empty-state"
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(state))
    monkeypatch.setattr(provider_store, "records", lambda root=None: [])
    policy = tmp_path / "policy.json"
    policy.write_text(json.dumps({
        "active": {"engine": "ollama", "model": "minicpm5-2b:q4"},
        "providers": {
            "llamacpp": {
                "enabled": True, "kind": "local",
                "base_url": "http://127.0.0.1:8081", "models": ["local"],
            },
            "ollama": {
                "enabled": True, "kind": "local",
                "base_url": "http://127.0.0.1:11434",
                "models": ["minicpm5-2b:q4"],
            },
        },
    }), encoding="utf-8")
    monkeypatch.setattr(provider_store, "POLICY_FILE", policy)
    monkeypatch.setattr(provider_store, "resolve_agent_key", lambda record: "")
    monkeypatch.setattr(provider_store, "load_mappings", lambda **kwargs: {})

    assert provider_store.records() == []
    assert len(provider_store.effective_records()) == 2
    record, provider_id, model, key = dm._workflow_record({})
    assert record["id"] == "ollama"
    assert provider_id == "ollama"
    assert model == "minicpm5-2b:q4"
    assert record.get("source") == "policy"
    assert key == ""


def test_a_harness_mapping_wins_over_the_default_ordering(tmp_path, monkeypatch):
    from adverge.phases import decision_models as dm
    from adverge.routing import provider_store

    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "state"))
    _write_records(tmp_path / "state", [{
        "id": "saved-local",
        "provider": "ollama",
        "base_url": "http://127.0.0.1:11434",
        "model": "saved-model",
        "models": [{"id": "saved-model"}],
        "key_required": False,
    }])
    monkeypatch.setattr(provider_store, "policy_records", lambda: [{
        "id": "mapped-policy",
        "provider": "vllm",
        "base_url": "http://127.0.0.1:8000",
        "model": "mapped-policy-model",
        "models": [{"id": "mapped-policy-model"}],
        "key_required": False,
        "source": "policy",
    }])
    monkeypatch.setattr(provider_store, "resolve_agent_key", lambda record: "")
    monkeypatch.setattr(provider_store, "load_mappings", lambda **kwargs: {
        "opencode": {"provider_id": "mapped-policy",
                     "model_id": "mapped-policy-model", "enabled": True}
    })

    record, provider_id, model, key = dm._workflow_record({})
    assert record["id"] == "mapped-policy"
    assert provider_id == "mapped-policy"
    assert model == "mapped-policy-model"
    assert key == ""


def test_no_usable_record_falls_back_to_the_local_chain(tmp_path, monkeypatch):
    from adverge.phases import decision_models as dm
    from adverge.routing import provider_store

    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setattr(provider_store, "effective_records", lambda root=None: [])
    monkeypatch.setattr(provider_store, "load_mappings", lambda **kwargs: {})
    assert dm._workflow_record({}) == (None, "", "", "")

    calls = []

    def fake_call(row, prompt, endpoint, opener, timeout):
        calls.append(row["id"])
        return ('{"domain": "software", "intent": "code", "coverage": '
                '"focused", "confidence": 0.8, "ambiguous": false, '
                '"senses": [], "reason": "x"}', "ok", "")

    monkeypatch.setattr(dm, "_call_ollama", fake_call)
    result = dm.classify("write a parser", {
        "models": [{"id": "decider-2B", "rank": 1}],
        "use_workflow_model": True,
    }, ["software", "general"], config={"query_understanding": {}})
    assert result["answer"]["method"] == "decision_model"
    assert calls == ["decider-2B"]
    assert all(row.get("harness") != "workflow" for row in result["attempts"])
