"""Binding-neutral coding routing: operator mappings, utility scope, no vendor gate."""
from __future__ import annotations

import asyncio

import pytest

from adverge.routing import ac_routing, provider_store


@pytest.fixture()
def bound_state(monkeypatch, tmp_path):
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "state"))
    provider_store.save_record({
        "id": "fake-a",
        "provider": "example",
        "display_name": "Fake A",
        "base_url": "https://fake-a.example/v1",
        "api_protocol": "openai-chat",
        "api_key_env": "FAKE_A_KEY",
        "key_required": False,
        "models": [{"id": "model-a", "name": "Model A"}],
        "model": "model-a",
    })
    provider_store.save_record({
        "id": "fake-b",
        "provider": "example",
        "display_name": "Fake B",
        "base_url": "https://fake-b.example/v1",
        "api_protocol": "openai-chat",
        "api_key_env": "FAKE_B_KEY",
        "key_required": False,
        "models": [{"id": "model-b", "name": "Model B"}],
        "model": "model-b",
    })
    provider_store.save_mappings({
        "opencode": {"provider_id": "fake-a", "model_id": "model-a", "enabled": True},
        "pi": {"provider_id": "fake-b", "model_id": "model-b", "enabled": True},
    })
    return tmp_path


def _config():
    return {
        "mode": "swarm_convergence",
        "modes": {
            "swarm_convergence": {"min_agents": 2, "max_agents": 2},
            "swarm_solo": {"min_agents": 1, "max_agents": 1},
        },
        "agents": [
            {"id": "opencode", "harness": "opencode", "api_backend": "", "api_base": ""},
            {"id": "pi", "harness": "pi", "api_backend": "", "api_base": ""},
            {"id": "omp", "harness": "omp", "api_backend": "", "api_base": ""},
        ],
    }


def test_mixed_harness_mappings_resolve_without_deepseek(bound_state):
    routes = ac_routing.resolve_mode_routes(
        "swarm_convergence", _config(), {"agents": ["opencode", "pi"]})
    assert [(row["harness"], row["provider_id"], row["model"], row["reason"])
            for row in routes] == [
        ("opencode", "fake-a", "model-a", "bound"),
        ("pi", "fake-b", "model-b", "bound"),
    ]


def test_unmapped_or_disabled_harness_has_a_named_reason(bound_state):
    config = _config()
    missing = ac_routing.validate_agent_route(config["agents"][2], config)
    assert missing["ok"] is False and missing["reason"] == "no_model"

    provider_store.save_mappings({
        "opencode": {"provider_id": "fake-a", "model_id": "model-a",
                     "enabled": False},
    })
    disabled = ac_routing.validate_agent_route(config["agents"][0], config)
    assert disabled["ok"] is False
    assert disabled["reason"].startswith("route_unavailable:")
    assert "disabled" in disabled["reason"]


def test_validate_pool_accepts_declared_foreign_backend_and_rejects_missing_route():
    from adverge.orchestrator import PoolError, validate_pool

    ok = {"agents": [{
        "id": "opencode", "harness": "opencode", "api_backend": "gpt-4",
        "api_base": "https://example.test/v1",
    }]}
    validate_pool(ok)
    bad = {"agents": [{"id": "opencode", "harness": "opencode",
                       "api_backend": "", "api_base": ""}]}
    with pytest.raises(PoolError) as caught:
        validate_pool(bad)
    assert "no complete model route" in str(caught.value)


def test_utility_scope_off_is_solo_and_on_honours_override():
    from adverge.stage_modes import effective_stage_mode, effective_utility_mode

    off = {"mode": "swarm_convergence", "ac_scope": {"utility": False}}
    assert effective_utility_mode(off, "query_understanding") == "swarm_solo"
    assert effective_stage_mode(off, "query_understanding") == "swarm_solo"
    on = {"mode": "swarm_convergence", "ac_scope": {"utility": True},
          "utility_modes": {"query_understanding": "swarm_relay"}}
    assert effective_utility_mode(on, "query_understanding") == "swarm_relay"
    assert effective_stage_mode({"mode": "swarm_sidekick",
                                 "ac_scope": {"utility": True}},
                                "query_understanding") == "swarm_sidekick"


def test_query_understanding_uses_the_utility_binding(bound_state):
    from adverge.phases.decision_models import _workflow_record

    config = _config()
    record, provider_id, model, _key = _workflow_record(
        config, {"mode": "swarm_convergence", "ac_scope": {"utility": False}})
    assert record["id"] == "fake-a"
    assert provider_id == "fake-a" and model == "model-a"


def test_request_schema_and_work_surface_advertise_utility_scope():
    from gui.backend import main as service
    from pathlib import Path

    schema = asyncio.run(service.get_schema())
    props = schema["properties"]["session_config"]["properties"]
    assert "ac_scope" in props and "utility_modes" in props
    source = (Path(__file__).resolve().parents[1]
              / "gui/frontend/surfaces/surface-work.js").read_text(encoding="utf-8")
    assert 'id: "pf-work-utility"' in source
    assert "session_config.ac_scope = { utility: state.utility !== false }" in source
    assert 'data-utility-mode' in source
    assert "session_config.utility_modes = utility_modes" in source


def test_cli_utility_flags_reach_the_request(monkeypatch):
    from adverge import cli

    captured = {}
    monkeypatch.setattr(cli, "api_post", lambda path, payload: (
        captured.update({"path": path, "payload": payload}) or {"task_id": "t1"}))
    rc = cli.main(["run", "task", "--mode", "swarm_solo",
                   "--no-ac-utility", "--utility-mode", "audit=swarm_relay"])
    assert rc == 0
    session = captured["payload"]["session_config"]
    assert session["ac_scope"] == {"utility": False}
    assert session["utility_modes"] == {"audit": "swarm_relay"}


def test_audit_stage_route_honours_utility_override(bound_state):
    session = {"mode": "swarm_convergence", "ac_scope": {"utility": True},
               "utility_modes": {"audit": "swarm_solo"}}
    route = ac_routing.resolve_stage_route("audit", _config(), session)
    assert route["ok"] is True
    assert route["mode"] == "swarm_solo"


def test_autosim_inherit_follows_the_operator_pi_binding(bound_state):
    from adverge import autosim_client

    resolved = autosim_client.resolve_agent(autosim_client.agent_pin())
    assert resolved["ok"] is True
    assert resolved["agent"] == "pi:fake-b/model-b"
