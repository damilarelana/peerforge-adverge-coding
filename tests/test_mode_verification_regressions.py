"""Regression tests for verification-gated mode acceptance.

Covers the audit defects where a mode reported an accepted verdict without an
actual verifier call (swarm_verifier) and where a failed verification gate was
still reported as `winner_selected` (swarm_convergence). All provider calls are
replaced by scripted fakes; no network is used.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest


PASSING = {
    "pytest": 0, "coverage_line": 0.95, "coverage_branch": 0.9,
    "canary_all_failed": True, "property_canary_passed": True,
    "mypy_exit": 0, "ruff_exit": 0, "assertion_strength": 3.0,
    "dead_code_lines": 0, "cyclomatic_complexity": 3.0,
    "proof_all_passed": True, "verification_passed": True,
}
FAILING = dict(PASSING, pytest=1, verification_passed=False,
               coverage_line=0.1, coverage_branch=0.1)


def _agents():
    return [
        {"id": ident, "harness": ident, "api_backend": "m",
         "api_base": "https://example.invalid/v1", "key_required": False}
        for ident in ("a", "b", "c")
    ]


def _config():
    return {
        "agents": _agents(),
        "modes": {"swarm_verifier": {"num_generators": 2,
                                    "verifier_threshold": 0.6}},
    }


def test_swarm_verifier_records_a_real_model_verifier_call(tmp_path, monkeypatch):
    from adverge.modes import swarm_verifier
    from adverge.phases import agent_spawner

    monkeypatch.setenv("ADVERGE_AGENT_MODE", "http")
    stage_calls = []

    def fake_run_stage(task_id, task_description, stage_index, config,
                       session_config, graph, cost_tracker, *, base=None,
                       task_dir=None, agents=None, rounds=None,
                       do_critique=True):
        stage_calls.append({"agents": list(agents or []),
                            "rounds": rounds, "do_critique": do_critique})
        return {
            "stage": 0, "status": "completed", "passed": True,
            "winner": "a", "output": "# Draft\n\nCandidate A",
            "verification": {"a": dict(PASSING), "b": dict(PASSING)},
            "agents": list(agents or []),
        }

    spawn_calls = []

    def fake_spawn(agent, phase, prompt, **kwargs):
        spawn_calls.append({"agent": agent.get("id"), "phase": phase,
                            "prompt": prompt})
        return agent_spawner.AgentResult(
            agent_id=str(agent.get("id")), phase=phase,
            text=json.dumps({
                "winner": "b", "verdict": "accepted",
                "scores": {"a": 0.8, "b": 0.9},
                "reason": "candidate b has the stronger tests",
            }),
            ok=True, backend="http", provider_id="p", attempts=1,
            duration_ms=12, meta={"invocation": "t.verifier.1"})

    monkeypatch.setattr(swarm_verifier, "run_stage", fake_run_stage)
    monkeypatch.setattr(agent_spawner, "spawn_agent", fake_spawn)
    result = swarm_verifier.run(
        "verifier-model", "write a function", _config(), {}, None, None,
        task_dir=tmp_path / "verifier-model")

    assert stage_calls and stage_calls[0]["agents"] == ["a", "b"]
    assert len(spawn_calls) == 1
    call = spawn_calls[0]
    assert call["agent"] == "c"
    assert call["phase"] == "VERIFIER"
    assert "ELIGIBLE PASSING CANDIDATES: a, b" in call["prompt"]
    assert result["status"] == "completed"
    assert result["winner"] == "b"
    assert result["verdict"] == "accepted"
    assert result["verification_passed"] is True
    stage_verifier = result["stages"][0]["verifier"]
    assert stage_verifier["mode"] == "model"
    assert stage_verifier["called"] is True
    assert stage_verifier["selected_by"] == "model"
    assert stage_verifier["call"]["ok"] is True
    assert result["verifier_call"]["called"] is True
    artifact = tmp_path / "verifier-model" / "verifier_result.json"
    assert artifact.is_file()
    saved = json.loads(artifact.read_text(encoding="utf-8"))
    assert saved["winner"] == "b" and saved["called"] is True


def test_swarm_verifier_cannot_accept_a_failed_verification_gate(
        tmp_path, monkeypatch):
    from adverge.modes import swarm_verifier
    from adverge.phases import agent_spawner

    monkeypatch.setenv("ADVERGE_AGENT_MODE", "http")

    def fake_run_stage(*args, **kwargs):
        return {
            "stage": 0, "status": "failed", "passed": False, "winner": "a",
            "output": "# Draft\n\nStub",
            "verification": {"a": dict(FAILING), "b": dict(FAILING)},
            "agents": ["a", "b"],
        }

    def fake_spawn(agent, phase, prompt, **kwargs):
        return agent_spawner.AgentResult(
            agent_id=str(agent.get("id")), phase=phase,
            text=json.dumps({"winner": "a", "verdict": "accepted",
                             "reason": "looks fine"}),
            ok=True, backend="http")

    monkeypatch.setattr(swarm_verifier, "run_stage", fake_run_stage)
    monkeypatch.setattr(agent_spawner, "spawn_agent", fake_spawn)
    result = swarm_verifier.run(
        "verifier-gate", "write a function", _config(), {}, None, None,
        task_dir=tmp_path / "verifier-gate")

    assert result["status"] == "failed"
    assert result["verdict"] == "rejected"
    assert result["verification_passed"] is False
    assert result["stages"][0]["verifier"]["gate_passed"] is False
    assert result["status"] != "winner_selected"
    # The candidate draft and verification rows remain on disk for inspection.
    assert result["stages"][0]["output"]
    assert result["verification"]


def test_swarm_verifier_offline_fallback_is_explicit(tmp_path, monkeypatch):
    from adverge.modes import swarm_verifier
    from adverge.phases import agent_spawner

    monkeypatch.setenv("ADVERGE_AGENT_MODE", "offline")

    def fake_run_stage(*args, **kwargs):
        return {
            "stage": 0, "status": "completed", "passed": True, "winner": "a",
            "output": "# Draft",
            "verification": {"a": dict(PASSING), "b": dict(PASSING)},
            "agents": ["a", "b"],
        }

    def forbidden_spawn(*args, **kwargs):
        raise AssertionError("offline transport must not call a provider")

    monkeypatch.setattr(swarm_verifier, "run_stage", fake_run_stage)
    monkeypatch.setattr(agent_spawner, "spawn_agent", forbidden_spawn)
    result = swarm_verifier.run(
        "verifier-offline", "write a function", _config(), {}, None, None,
        task_dir=tmp_path / "verifier-offline")

    assert result["status"] == "completed"
    assert result["verdict"] == "accepted"
    payload = result["stages"][0]["verifier"]
    assert payload["mode"] == "deterministic_fallback"
    assert payload["called"] is False
    assert payload["fallback_reason"] == "agent transport is offline"


def test_swarm_convergence_does_not_report_winner_selected_on_failed_verification(
        tmp_path, monkeypatch):
    from adverge.modes import swarm_convergence

    def fake_run_stage(task_id, stage_text, stage_index, config,
                       session_config, graph, cost_tracker, *, base=None,
                       task_dir=None, agents=None, rounds=None,
                       do_critique=True, coordination=None):
        return {"stage": stage_index, "status": "winner_selected",
                "passed": False, "winner": "a", "rounds": 1,
                "agents": ["a", "b"], "output": "# Failed draft",
                "verification": {"a": dict(FAILING), "b": dict(FAILING)}}

    monkeypatch.setattr(swarm_convergence, "run_stage", fake_run_stage)
    task_dir = tmp_path / "conv-failed"
    result = swarm_convergence.run(
        "conv-failed", "write a function",
        {"agents": _agents(),
         "modes": {"swarm_convergence": {"min_agents": 2, "max_agents": 2}}},
        {"agents": ["a", "b"]}, None, None, task_dir=task_dir)

    assert result["status"] == "failed"
    assert result["verification_passed"] is False
    assert result["status"] != "winner_selected"
    assert result["stages"][0]["status"] == "failed"
    assert "winner_selected" not in json.dumps(result)
    # Artifacts are preserved: stage output and result.json remain readable.
    assert result["stages"][0]["output"] == "# Failed draft"
    assert (task_dir / "final" / "stage_output.md").is_file()
    saved = json.loads((task_dir / "result.json").read_text(encoding="utf-8"))
    assert saved["status"] == "failed"


def test_swarm_verifier_call_failure_is_not_silently_accepted(
        tmp_path, monkeypatch):
    from adverge.modes import swarm_verifier
    from adverge.phases import agent_spawner

    monkeypatch.setenv("ADVERGE_AGENT_MODE", "http")

    def fake_run_stage(*args, **kwargs):
        return {
            "stage": 0, "status": "completed", "passed": True, "winner": "a",
            "output": "# Draft",
            "verification": {"a": dict(PASSING), "b": dict(PASSING)},
            "agents": ["a", "b"],
        }

    def failed_spawn(agent, phase, prompt, **kwargs):
        return agent_spawner.AgentResult(
            agent_id=str(agent.get("id")), phase=phase, text="", ok=False,
            backend="http", attempts=3, duration_ms=5,
            error="all providers failed for agent c after 3 attempt(s): HTTP 503")

    monkeypatch.setattr(swarm_verifier, "run_stage", fake_run_stage)
    monkeypatch.setattr(agent_spawner, "spawn_agent", failed_spawn)
    result = swarm_verifier.run(
        "verifier-call-fail", "write a function", _config(), {}, None, None,
        task_dir=tmp_path / "verifier-call-fail")

    assert result["status"] == "failed"
    assert result["verdict"] == "rejected"
    assert result["verifier_call"]["called"] is True
    assert result["verifier_call"]["ok"] is False
    assert "HTTP 503" in result["verifier_result"]["reason"]
    assert result["verifier_result"]["mode"] == "model"
