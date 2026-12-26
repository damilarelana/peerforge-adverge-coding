"""Cost, approvals, scheduling, sessions, proofs, holdout, promotion."""
from __future__ import annotations

import pytest

from adverge.subsystems.approvals import Approval, ApprovalStore
from adverge.subsystems.champion_challenger import decide
from adverge.subsystems.clean_session_runner import CleanSession, run
from adverge.subsystems.cost_aggregator import aggregate, budget_state, per_run
from adverge.subsystems.goodhart_defense import Holdout
from adverge.subsystems.non_interruption_scheduler import Scheduler, Window
from adverge.subsystems.red_before_green import Proof, record, reject_green_only, verify
from adverge.subsystems.regeneration_detector import compare, is_regeneration
from adverge.subsystems.stateless_runner import (new_agent_state,
                                                prepare_agent_context)


def test_cost_aggregation_counts_incomplete_records():
    report = aggregate([
        {"mode": "swarm_convergence", "cost_usd": 0.2, "input_tokens": 10, "output_tokens": 5},
        {"mode": "swarm_convergence", "cost_usd": 0.3, "input_tokens": 5, "output_tokens": 5},
        {"mode": "swarm_solo"},  # no cost
    ], group_by="mode")
    assert report["total"]["records"] == 3
    assert report["total"]["complete"] == 2
    assert report["total"]["incomplete"] == 1
    assert report["total"]["cost_usd"] == 0.5
    assert report["groups"]["swarm_convergence"]["cost_usd"] == 0.5
    assert report["groups"]["swarm_solo"]["incomplete"] == 1
    assert budget_state(0.5, None)["state"] == "OK"
    assert budget_state(0.95, 1.0)["state"] == "WARNING"
    assert budget_state(1.5, 1.0)["state"] == "STOPPED"
    assert per_run({"t1": {"cost_usd": 0.1}})[0]["task_id"] == "t1"


def test_approvals_fail_closed_and_support_revocation(tmp_path):
    store = ApprovalStore(tmp_path / "approvals.jsonl")
    assert store.decide(action="deploy")["allowed"] is False
    store.record(Approval("A1", "deploy", "prod", "alice", "release 9.10"))
    allowed = store.decide(action="deploy", scope="prod")
    assert allowed["allowed"] is True
    assert allowed["approval"]["actor"] == "alice"
    store.revoke("A1", actor="alice", reason="bad build")
    assert store.decide(action="deploy", scope="prod")["allowed"] is False
    with pytest.raises(ValueError):
        store.record(Approval("A2", "deploy", "prod", "", "no actor"))
    with pytest.raises(ValueError):
        store.revoke("missing", actor="alice", reason="x")


def test_expired_approval_is_not_allowed(tmp_path):
    store = ApprovalStore(tmp_path / "a.jsonl")
    store.record(Approval("A1", "deploy", "prod", "alice", "once",
                          ts="2020-01-01T00:00:00Z",
                          expires_at="2020-01-02T00:00:00Z"))
    assert store.decide(action="deploy", scope="prod")["allowed"] is False


def test_scheduler_windows_and_interval():
    scheduler = Scheduler(windows=[Window(22, 6)], min_interval_seconds=60)
    assert scheduler.allowed(now=1000, hour=23)["allowed"] is True
    outside = scheduler.allowed(now=1000, hour=12)
    assert outside["allowed"] is False and outside["reason"] == "outside quiet windows"
    assert scheduler.next_window_start(12) == 22
    scheduler.record_run(now=1000)
    blocked = scheduler.allowed(now=1030, hour=23)
    assert blocked["allowed"] is False and blocked["reason"] == "minimum interval"
    assert scheduler.allowed(now=1200, hour=23)["allowed"] is True


def test_clean_session_reports_leftovers_and_removes_the_tree(tmp_path):
    with CleanSession(tmp_path) as session:
        workspace = session.path
        (workspace / "left.txt").write_text("x")
        assert workspace.exists()
    assert not workspace.exists()
    assert session.leftovers == ["left.txt"]
    def work(ws):
        (ws / "x").write_text("y")
        return "done"

    result = run(work, parent=tmp_path)
    assert result["ok"] is True and result["value"] == "done"
    assert result["cleanup"]["was_clean"] is False
    failing = run(lambda ws: 1 / 0, parent=tmp_path)
    assert failing["ok"] is False and "ZeroDivision" in failing["error"]
    assert failing["cleanup"]["cleaned"] is True


def test_stateless_context_redacts_secrets_and_bounds_history():
    history = [{"turn": index} for index in range(80)]
    context = prepare_agent_context(task="fix it", role="critic",
                                    history=history,
                                    notes={"api_key": "sk-live", "model": "flash"})
    assert len(context["history"]) == 50
    assert context["notes"]["api_key"] == "***"
    assert context["notes"]["model"] == "flash"
    explicit = prepare_agent_context(task="fix it", role="critic",
                                     notes={"api_key": "sk-live"},
                                     include_secrets=True)
    assert explicit["notes"]["api_key"] == "sk-live"
    with pytest.raises(ValueError):
        prepare_agent_context(task="", role="critic")
    assert new_agent_state()["turn"] == 0


def test_red_before_green_requires_both_observations():
    proof = record("T-1", red={"exit": 1, "output": "fail"},
                   green={"exit": 0, "output": "ok"})
    assert proof.proved is True
    assert verify([proof])["ok"] is True
    green_only = record("T-2", red={"exit": 0}, green={"exit": 0})
    assert green_only.proved is False
    assert verify([green_only])["ok"] is False
    with pytest.raises(ValueError):
        record("T-3", red={"exit": 1, "provenance": "SYNTHETIC"},
               green={"exit": 0})
    with pytest.raises(ValueError):
        reject_green_only({"exit": 0})


def test_regeneration_detector_separates_edit_from_rewrite():
    before = "line\n" * 20
    edited = before + "one more line\n"
    change = compare("a.py", before, edited)
    assert change.regeneration is False and change.added_lines >= 1
    rewritten = "".join("different %d\n" % index for index in range(20))
    big = compare("a.py", before, rewritten)
    assert big.regeneration is True and big.shared_ratio < 0.5
    same = compare("a.py", before, before)
    assert same.unchanged is True and same.regeneration is False
    assert is_regeneration(["a\n" * 10, "b\n" * 10]) is True
    assert is_regeneration(["a\n" * 10]) is False
    with pytest.raises(ValueError):
        compare("a.py", "x", "y", threshold=0)


def test_goodhart_holdout_requires_a_reason():
    holdout = Holdout()
    partition = holdout.partition([str(index) for index in range(10)],
                                  holdout_ratio=0.2)
    assert partition["holdout"] == 2
    assert all(item not in holdout.holdout for item in holdout.training_ids())
    with pytest.raises(PermissionError):
        holdout.holdout_ids()
    assert holdout.attempts == 1
    assert holdout.holdout_ids(reason="final evaluation")
    assert holdout.summary()["releases"] == 1
    assert holdout.leak_check(["0", "1"])["ok"] is True
    leaked = holdout.leak_check(list(holdout.holdout))
    assert leaked["ok"] is False and leaked["count"] == 2


def test_champion_challenger_needs_a_margin():
    champion = [0.6, 0.6, 0.6]
    better = [0.9, 0.9, 0.9]
    promoted = decide(champion, better, margin=0.05)
    assert promoted.promote is True
    assert promoted.margin == pytest.approx(0.3)
    tied = decide(champion, champion, margin=0.05)
    assert tied.promote is False
    regressed = decide(champion, [0.1, 0.1, 0.1], margin=0.05)
    assert regressed.promote is False and "regressed" in regressed.reason
    too_few = decide([0.6], [0.9], min_samples=3)
    assert too_few.promote is False and "samples" in too_few.reason
