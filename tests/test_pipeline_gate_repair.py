"""Automatic gate -> REVISE-stage repair wired into the coding run_pipeline."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import adverge.orchestrator as orchestrator
from adverge.adversarial import providers
from adverge.phases import model_revise


BAD = "BAD CLAIM: metformin cured every patient in one week."
GOOD = (
    "# Delivery note\n\n"
    "Metformin lowered HbA1c by 1.2 percentage points versus placebo in adults "
    "with type 2 diabetes over six months [1]. The implementation and its "
    "regression test were checked against the cited trial record.\n\n"
    "| Measure | Value |\n|---|---:|\n| HbA1c change | 1.2 percentage points |\n"
)


def _lane_reply(lane: str, violations: list) -> str:
    return json.dumps({
        "lane": lane,
        "verdict": "FAIL" if violations else "PASS",
        "violations": violations,
        "notes": [],
        "gaps": [],
    })


def _install_gate(monkeypatch):
    def build_provider_invoke(*, saved_only=False, timeout=0):
        def invoke(lane, prompt, context):
            if lane == "spec_compliance" and "BAD CLAIM" in prompt:
                return _lane_reply(lane, [{
                    "severity": "high", "category": "spec",
                    "title": "Unsupported claim in final artifact",
                    "contract": "Every delivered claim must be supported by the task.",
                    "impact": "The artifact asserts an unsupported result.",
                    "evidence": "BAD CLAIM appears in final/stage_output.md",
                    "remediation": "Replace the unsupported claim with the supported value.",
                    "test_requirement": "Re-run the adversarial gate on the repaired artifact.",
                }])
            return _lane_reply(lane, [])
        return invoke, {}, {"available": True, "provider_id": "fake", "model": "fake"}

    monkeypatch.setattr(providers, "build_provider_invoke", build_provider_invoke)


def _setup(monkeypatch, tmp_path, mode_text: str, repaired: str):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ADVERGE_ADVERSARIAL_AUTO", "1")
    _install_gate(monkeypatch)
    config = {
        "agents": [{"id": "offline-test", "harness": "offline-test"}],
        "meta": {"max_cost_per_run": 10.0},
        "adversarial_gate": {"enabled": True,
                             "repair": {"enabled": True, "max_rounds": 1}},
    }
    monkeypatch.setattr(orchestrator, "validate_config", lambda cfg: None)
    monkeypatch.setattr(orchestrator, "validate_pool", lambda cfg: None)
    monkeypatch.setattr(orchestrator, "validate_readiness",
                        lambda *args, **kwargs: (True, []))
    calls = {"revise": []}

    def fake_mode(task_id, task_description, cfg, session_config, graph,
                  cost_tracker, *, base=None, task_dir=None):
        tdir = Path(task_dir)
        final = tdir / "final" / "stage_output.md"
        final.parent.mkdir(parents=True, exist_ok=True)
        final.write_text(mode_text, encoding="utf-8")
        return {"task_id": task_id, "mode": "swarm_solo", "status": "completed",
                "producer": "offline-test", "winner": "offline-test",
                "stages": [{"stage": 0, "winner": "offline-test", "passed": True,
                            "output": mode_text}],
                "plan": {"selected": ["offline-test"]}}

    monkeypatch.setitem(orchestrator.MODES, "swarm_solo", fake_mode)

    def fake_revise(task_id, drafts, by_critic, stage, round_no, cfg, **kwargs):
        calls["revise"].append({"drafts": dict(drafts), "by_critic": by_critic,
                                "round": round_no})
        return {agent: repaired for agent in drafts}

    monkeypatch.setattr(model_revise, "revise", fake_revise)
    return config, calls


def test_run_pipeline_automatically_reenters_revise_and_regates(tmp_path, monkeypatch):
    config, calls = _setup(monkeypatch, tmp_path, BAD, GOOD)
    result = orchestrator.run_pipeline(
        "coding-repair-ok", "Deliver the supported HbA1c result.",
        {"mode": "swarm_solo"}, config=config, base_dir=tmp_path / "tasks")
    assert result["status"] == "completed"
    assert result["adversarial_review"]["verdict"] in ("PASS", "PASS_WITH_NOTES")
    assert result["gate_repair"]["status"] == "passed"
    assert result["gate_repair"]["stage"] == "revise"
    assert result["gate_repair"]["changed_stages"] == ["revise"]
    assert result["gate_repair"]["best_revision"] == 1
    assert len(calls["revise"]) == 1
    gate_tickets = calls["revise"][0]["by_critic"]["gate"]
    ticket = next(
        row for row in gate_tickets
        if "Unsupported claim in final artifact" in row["suggestion"])
    assert "Replace the unsupported claim with the supported value." in ticket["suggestion"]
    artifact = tmp_path / "tasks" / "coding-repair-ok" / "final" / "stage_output.md"
    assert artifact.read_text(encoding="utf-8") == GOOD
    assert (tmp_path / "tasks" / "coding-repair-ok" / "repair_lineage.json").is_file()
    assert result["strategy_lead"]["decision"] == "approve"
    task_dir = tmp_path / "tasks" / "coding-repair-ok"
    assert (task_dir / "strategy_charter.json").is_file()
    mailbox = [json.loads(line) for line in
               (task_dir / "strategy_mailbox.jsonl").read_text(encoding="utf-8").splitlines()
               if line.strip()]
    kinds = [row["kind"] for row in mailbox]
    assert "charter" in kinds and "gate_blocked" in kinds and "decision" in kinds


def test_run_pipeline_restores_best_when_findings_persist(tmp_path, monkeypatch):
    config, calls = _setup(monkeypatch, tmp_path, BAD, BAD + " Still unsupported.")
    result = orchestrator.run_pipeline(
        "coding-repair-stuck", "Deliver the supported HbA1c result.",
        {"mode": "swarm_solo"}, config=config, base_dir=tmp_path / "tasks")
    assert result["status"] == "blocked"
    assert result["adversarial_review_blocked"] is True
    assert result["gate_repair"]["status"] == "no_progress"
    assert result["gate_repair"]["best_revision"] == 0
    assert len(calls["revise"]) == 1
    artifact = tmp_path / "tasks" / "coding-repair-stuck" / "final" / "stage_output.md"
    assert artifact.read_text(encoding="utf-8") == BAD


def test_run_pipeline_gate_repair_skipped_when_disabled(tmp_path, monkeypatch):
    config, calls = _setup(monkeypatch, tmp_path, BAD, GOOD)
    config["adversarial_gate"]["repair"]["enabled"] = False
    result = orchestrator.run_pipeline(
        "coding-repair-off", "Deliver the supported HbA1c result.",
        {"mode": "swarm_solo"}, config=config, base_dir=tmp_path / "tasks")
    assert result["status"] == "blocked"
    assert result["gate_repair"]["status"] == "skipped"
    assert calls["revise"] == []
