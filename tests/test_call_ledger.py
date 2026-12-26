"""The per-call ledger contract, pinned in the coding pipeline.

A stage mode that does not change the recorded calls is a label. This suite pins
the row shape the audit kernel validates, the mode attribution the pipeline
passes to each model layer, and the call table the workbench preview reads.

Contract: ``mode-audit/CALL-LEDGER-CONTRACT.md`` (``adverge-call-ledger/1``).
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from adverge import stage_modes
from adverge import call_ledger

REQUIRED = ("schema", "ts", "task_id", "stage", "mode", "mode_source", "role",
            "route", "provider_id", "model", "calls", "tokens", "usage",
            "usage_source", "latency_ms", "cost", "cost_state", "status")


def _result(**over):
    base = dict(agent_id="a", phase="GENERATE", text="x", ok=True,
                backend="http", input_tokens=7, output_tokens=5,
                duration_ms=123, provider_id="deepseek", meta={"model": "m-1"})
    base.update(over)
    return SimpleNamespace(**base)


def _read(tmp_path, task="t1"):
    path = call_ledger.path_for(task, tmp_path)
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def test_a_recorded_result_carries_the_contract(tmp_path):
    payload = call_ledger.record_result(
        "t1", "generate", "swarm_convergence", "global", _result(), root=tmp_path)
    assert set(REQUIRED) <= set(payload)
    assert payload["schema"] == call_ledger.SCHEMA
    assert payload["stage"] == "generate"
    assert payload["route"] == "deepseek/m-1"
    assert payload["tokens"] == {"input": 7, "output": 5, "total": 12}
    assert payload["latency_ms"] == 123
    assert payload["cost"] is None
    assert payload["cost_state"] == "unaccounted"
    assert _read(tmp_path)[0]["task_id"] == "t1"


def test_an_error_call_is_still_recorded(tmp_path):
    payload = call_ledger.record_result(
        "t1", "revise", "swarm_relay", "override",
        _result(ok=False, error="boom"), root=tmp_path)
    assert payload["status"] == "error"
    assert payload["calls"] == 1


def test_the_modes_that_spend_nothing_say_zero():
    assert stage_modes.calls_by_mode("critique")["swarm_solo"] == 0
    assert stage_modes.calls_by_mode("revise")["swarm_solo"] == 0
    # The stage layer is deterministic under solo; the pipeline still drafts.
    assert stage_modes.calls_by_mode("generate")["swarm_solo"] == 1


def test_batch_decompose_is_deterministic_not_a_model_stage():
    assert "batch_decompose" in stage_modes.DETERMINISTIC_STAGES
    assert stage_modes.calls_by_mode("batch_decompose") is None
    assert not stage_modes.calls_boundary("batch_decompose")


def test_only_the_two_model_layers_take_a_stage_override():
    assert stage_modes.STAGE_OVERRIDE_STAGES == ("critique", "revise")
    session = {"mode": "swarm_convergence",
               "stage_modes": {"critique": "swarm_solo"}}
    assert stage_modes.effective_stage_mode(session, "critique") == "swarm_solo"
    assert stage_modes.effective_stage_mode(session, "generate") == "swarm_convergence"


def test_the_pipeline_passes_the_stage_mode_to_each_layer(monkeypatch, tmp_path):
    """The recorded mode is the mode the layer ran under, not a constant."""
    from adverge.phases import agent_spawner, model_critique

    # The test writes rows, so it writes them into its own directory rather
    # than the repository ledger.
    monkeypatch.setenv("ADVERGE_LEDGER_DIR", str(tmp_path))
    seen = []

    def fake_spawn(agent, phase, prompt, **kwargs):
        seen.append(phase)
        return _result(phase=phase)

    monkeypatch.setattr(agent_spawner, "agent_mode", lambda: "http")
    monkeypatch.setattr(agent_spawner, "spawn_agent", fake_spawn)
    model_critique.critique(
        "t9", ["a", "b"], {"a": "x", "b": "y"}, 0, 1,
        {"agents": [{"id": "a"}, {"id": "b"}]},
        mode="swarm_relay", mode_source="override")
    rows = call_ledger.read("t9")
    assert seen == ["CRITIQUE", "CRITIQUE"]
    assert {(row["mode"], row["mode_source"]) for row in rows} == {
        ("swarm_relay", "override")}


def test_a_mode_runs_without_a_caller_supplied_cost_tracker(tmp_path, monkeypatch):
    """The public mode API documents the tracker as optional; it must not crash."""
    monkeypatch.setenv("ADVERGE_LEDGER_DIR", str(tmp_path / "ledger"))
    from adverge.modes import swarm_solo

    out = swarm_solo.run(
        "t-nocost", "Write add(a, b).",
        {"agents": [{"id": "a"}]}, {"agents": ["a"]}, None, None,
        task_dir=tmp_path / "task")
    assert out["status"] in ("completed", "failed")
    assert (tmp_path / "task" / "final" / "stage_output.md").exists()
