"""Task-tree coordination integrated into swarm_phased, patterns, phases and convergence."""
from __future__ import annotations

import json
from pathlib import Path

from adverge.orchestration.task_coordination import (
    TaskTreeRun,
    coordination_settings,
)


def test_settings_default_on_with_explicit_opt_out_and_invalid_adapter():
    assert coordination_settings({}, {})["enabled"] is True
    assert coordination_settings({"coordination": False}, {})["enabled"] is False
    assert coordination_settings(
        {"coordination": {"adapter": "task_tree", "enabled": False}}, {})["enabled"] is False
    # Explicit per-adapter opt-out must disable coordination.
    assert coordination_settings(
        {"coordination": {"task_tree": False}}, {})["enabled"] is False
    assert coordination_settings(
        {"coordination": {"task_tree": True}}, {})["enabled"] is True
    assert coordination_settings(
        {"coordination": "off"}, {})["enabled"] is False
    unknown = coordination_settings({"coordination": {"adapter": "carrier-pigeon"}},
                                    {})
    assert unknown["enabled"] is False
    assert "unknown_coordination_adapter" in unknown["reason"]
    # session overrides config
    assert coordination_settings({"coordination": True},
                                 {"coordination": False})["enabled"] is False


def test_task_tree_run_claims_lands_failures_honestly_and_persists(tmp_path):
    run = TaskTreeRun.for_run(
        config={}, session={}, task_id="coord-unit", task_dir=tmp_path,
        goal="prove", lead="coordinator")
    assert run.enabled is True
    root = tmp_path / "coordination" / "board.json"
    assert root.is_file()
    first = run.claim_leaf("h1", phase="plan", label="first")
    second = run.claim_leaf("h2", phase="plan", label="second")
    assert first and second
    run.land_leaf("h1", first, ok=True, evidence="done")
    run.land_leaf("h2", second, ok=False, evidence="provider failed")
    summary = run.summary()
    assert summary["enabled"] is True
    assert summary["adapter"] == "task_tree"
    assert summary["progress"]["landed"] >= 1
    assert summary["progress"]["complete"] is False
    board = json.loads(root.read_text(encoding="utf-8"))
    notes = [row for row in board["board"]["messages"]
             if row["kind"] == "notes"]
    assert any("attempt failed" in str(row["payload"].get("text") or "")
               for row in notes)


def test_phased_mode_uses_task_tree_coordination_and_opt_out(tmp_path):
    from adverge.modes import swarm_phased

    def fake_stage(sub_id, prompt, index, config, session, graph, tracker, *,
                   base=None, task_dir=None, agents=None, rounds=None,
                   do_critique=True, **kwargs):
        return {"output": "# proof\nanswer", "passed": True, "error": ""}

    def fake_judge(role, prompt, meta, scope):
        return {"text": "VERDICT: ACCEPT\nok"}

    result = swarm_phased.run_swarm_phased(
        "phased-coord", "prove the claim",
        {"modes": {"swarm_phased": {"explorers": 1, "team": 1, "rounds": 1,
                                    "workers": 1}}},
        {}, task_dir=tmp_path / "phased-coord", run_stage_fn=fake_stage,
        judge_fn=fake_judge)
    assert result["status"] == "completed"
    coordination = result["coordination"]
    assert coordination["enabled"] is True
    assert coordination["adapter"] == "task_tree"
    assert coordination["progress"]["landed"] >= 4
    board_path = tmp_path / "phased-coord" / "coordination" / "board.json"
    assert board_path.is_file()
    board = json.loads(board_path.read_text(encoding="utf-8"))
    kinds = {row["kind"] for row in board["board"]["messages"]}
    assert {"announce", "subtasks", "landed"} <= kinds
    saved = json.loads((tmp_path / "phased-coord" / "result.json").read_text(
        encoding="utf-8"))
    assert saved["mode"] == "swarm_phased"
    assert saved["coordination"]["enabled"] is True

    opted_out = swarm_phased.run_swarm_phased(
        "phased-off", "prove the claim",
        {"modes": {"swarm_phased": {"explorers": 1, "team": 1, "rounds": 1,
                                    "workers": 1}}},
        {"coordination": {"task_tree": False}},
        task_dir=tmp_path / "phased-off", run_stage_fn=fake_stage,
        judge_fn=fake_judge)
    assert opted_out["coordination"]["enabled"] is False
    assert not (tmp_path / "phased-off" / "coordination" / "board.json").exists()


def test_pattern_runner_coordinates_direct_calls(tmp_path):
    from adverge.orchestration.patterns import PatternRunner

    def run_agent(role, prompt, meta, scope):
        return {"text": "# result\nok"}

    def check(role, prompt, meta, scope):
        return {"text": "VERDICT: ACCEPT\nok"}

    runner = PatternRunner(
        task_id="pattern-coord", task_dir=tmp_path, run_agent=run_agent,
        check=check, pattern_id="review_a_draft",
        inputs={"draft": "text", "task": "review this"}, workers=1,
        goal="review", config={}, session={})
    summary = runner.run()
    assert summary["status"] == "completed"
    assert summary["coordination"]["enabled"] is True
    assert summary["coordination"]["progress"]["landed"] >= 2
    assert (tmp_path / "coordination" / "board.json").is_file()


def test_convergence_mode_uses_task_tree_coordination(tmp_path, monkeypatch):
    from adverge.modes import swarm_convergence

    def fake_run_stage(task_id, stage_text, stage_index, config, session_config,
                       graph, cost_tracker, *, base=None, task_dir=None,
                       agents=None, rounds=None, do_critique=True,
                       coordination=None):
        assert coordination is not None
        node = coordination.claim_leaf("opencode", phase="stage-%d" % stage_index,
                                       label="opencode")
        coordination.land_leaf("opencode", node, ok=True, evidence="draft")
        return {"stage": stage_index, "status": "completed", "passed": True,
                "winner": "opencode", "rounds": 1, "agents": ["opencode"],
                "converged": True}

    monkeypatch.setattr(swarm_convergence, "run_stage", fake_run_stage)
    result = swarm_convergence.run(
        "conv-coord", "write a note", {"agents": [{"id": "opencode"}]},
        {"agents": ["opencode"]}, None, None, task_dir=tmp_path)
    assert result["status"] == "completed"
    assert result["coordination"]["enabled"] is True
    assert result["coordination"]["progress"]["landed"] >= 2
    assert (tmp_path / "coordination" / "board.json").is_file()
    assert (tmp_path / "result.json").is_file()

    opt_out_dir = tmp_path / "off"
    result_off = swarm_convergence.run(
        "conv-off", "write a note", {"agents": [{"id": "opencode"}]},
        {"agents": ["opencode"], "coordination": False}, None, None,
        task_dir=opt_out_dir)
    assert result_off["coordination"]["enabled"] is False
    assert not (opt_out_dir / "coordination" / "board.json").exists()
