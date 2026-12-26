"""Coding stage modes and the model critique/revise layers."""
from __future__ import annotations

import json
from types import SimpleNamespace

from adverge.phases import model_critique, model_revise
from adverge.stage_modes import effective_stage_mode


def test_stage_mode_override_wins_over_global():
    session = {"mode": "swarm_solo", "stage_modes": {"critique": "swarm_convergence"}}
    assert effective_stage_mode(session, "critique") == "swarm_convergence"
    assert effective_stage_mode(session, "revise") == "swarm_solo"
    assert effective_stage_mode({"mode": "swarm_sidekick"}, "generate") == "swarm_sidekick"


def test_model_critique_parses_the_live_response(monkeypatch, tmp_path):
    from adverge.phases import agent_spawner

    monkeypatch.setattr(agent_spawner, "agent_mode", lambda: "http")
    monkeypatch.setattr(agent_spawner, "spawn_agent", lambda *a, **k: SimpleNamespace(
        ok=True, text=json.dumps([{
            "target_agent": "b", "severity": "high",
            "evidence": "returns None", "suggestion": "return an int"}])))
    out = model_critique.critique(
        "t1", ["a", "b"], {"a": "def f(): pass", "b": "def g(): pass"},
        0, 1, {"agents": [{"id": "a"}, {"id": "b"}]}, base=tmp_path)
    assert any(row["target_agent"] == "b" for row in out["a"])
    assert any(row["suggestion"] == "return an int" for row in out["a"])


def test_model_revise_accepts_a_complete_draft(monkeypatch, tmp_path):
    from adverge.phases import agent_spawner

    monkeypatch.setattr(agent_spawner, "agent_mode", lambda: "http")
    monkeypatch.setattr(agent_spawner, "spawn_agent", lambda *a, **k: SimpleNamespace(
        ok=True, text="```python\ndef f():\n    return 1\n```\n```python-tests\ndef test_f():\n    assert f() == 1\n```"))
    out = model_revise.revise(
        "t1", {"a": "def f(): pass"},
        {"b": [{"target_agent": "a", "severity": "high", "suggestion": "implement"}]},
        0, 2, {"agents": [{"id": "a"}]}, base=tmp_path)
    assert "return 1" in out["a"]
    assert "test_f" in out["a"]


def test_two_modes_take_two_different_paths(monkeypatch):
    """Same global mode, two drafts: solo stage overrides remove the model calls."""
    from adverge import convergence
    from adverge.modes import _common
    from adverge.phases import model_critique, model_revise, revise as revise_phase

    def run(session):
        calls = {"critique": 0, "revise": 0, "deterministic": 0}
        originals = (_common.generate, _common.verify_draft,
                     _common.check_convergence, _common.write_ledger_entry,
                     _common.composite_score, model_critique.critique,
                     model_revise.revise, revise_phase.revise,
                     convergence.gate_pass)
        rounds = {"n": 0}

        def converge(*_args, **_kwargs):
            rounds["n"] += 1
            return (False, None) if rounds["n"] == 1 else (True, "a")

        def critic(*_args, **_kwargs):
            calls["critique"] += 1
            return {"a": [{"target_agent": "b", "severity": "high",
                           "lens": "correctness", "evidence": "x", "suggestion": "y"}],
                    "b": [{"target_agent": "a", "severity": "high",
                           "lens": "correctness", "evidence": "x", "suggestion": "y"}]}

        def reviser(*_args, **_kwargs):
            calls["revise"] += 1
            return {"a": "draft a", "b": "draft b"}

        def deterministic(*_args, **_kwargs):
            calls["deterministic"] += 1
            return {"a": "draft a", "b": "draft b"}

        class Tracker:
            def tokens_for(self, _agent_id):
                return 1

        try:
            _common.generate = lambda *a, **k: {"a": "draft a", "b": "draft b"}
            _common.verify_draft = lambda *a, **k: {
                "pytest": 0, "coverage_line": 1.0, "coverage_branch": 1.0,
                "canary_all_failed": 0, "mypy_exit": 0, "ruff_exit": 0}
            _common.check_convergence = converge
            _common.write_ledger_entry = lambda *a, **k: None
            _common.composite_score = lambda *a, **k: 1.0
            model_critique.critique = critic
            model_revise.revise = reviser
            revise_phase.revise = deterministic
            convergence.gate_pass = lambda *a, **k: True
            record = _common.run_stage("t1", "task", 0, {}, session, None,
                                       Tracker(), rounds=2, agents=["a", "b"])
        finally:
            (_common.generate, _common.verify_draft, _common.check_convergence,
             _common.write_ledger_entry, _common.composite_score,
             model_critique.critique, model_revise.revise, revise_phase.revise,
             convergence.gate_pass) = originals
        assert record["winner"] == "a"
        return calls

    model_path = run({"mode": "swarm_convergence"})
    solo_path = run({"mode": "swarm_convergence",
                     "stage_modes": {"critique": "swarm_solo",
                                     "revise": "swarm_solo"}})
    assert model_path["critique"] > 0 and model_path["revise"] > 0
    assert solo_path == {"critique": 0, "revise": 0, "deterministic": 1}
