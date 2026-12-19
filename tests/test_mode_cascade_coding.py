"""Coding modes bind roles and hydrate only the agents the mode selected."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from adverge.modes.swarm_relay import resolve_roles
from adverge.phases import agent_spawner, workspace
from adverge.phases.generate import generate


def test_relay_roles_are_agent_ids_not_labels():
    config = {
        "agents": [{"id": "alpha"}, {"id": "beta"}, {"id": "gamma"}],
        "modes": {"swarm_relay": {"roles": {"generator": "alpha", "tester": "beta", "fixer": "gamma"}}},
    }
    assert resolve_roles(config, {}) == {"generator": "alpha", "tester": "beta", "fixer": "gamma"}


def test_generate_spawns_only_the_selected_agents(monkeypatch, tmp_path: Path):
    calls = []

    def fake_spawn(agent, phase, prompt, **kwargs):
        calls.append((agent["id"], phase))
        return SimpleNamespace(ok=True, text="draft from " + agent["id"])

    monkeypatch.setattr(agent_spawner, "spawn_agent", fake_spawn)
    monkeypatch.setattr("adverge.phases.generate.offline_draft", lambda *a, **k: "seed")
    config = {"agents": [{"id": "alpha"}, {"id": "beta"}, {"id": "gamma"}]}
    drafts = generate("t1", "task", ["beta"], config, tmp_path, 0, 1)
    assert list(drafts) == ["beta"]
    assert calls == [("beta", "GENERATE")]
