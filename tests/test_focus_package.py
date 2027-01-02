"""Focus sentinel shapes, drift/tangent signals, intent, preservation, RSI."""
from __future__ import annotations

import json

import pytest

from adverge.sentinel.dormant.hooks import prune_to_dormant
from adverge.sentinel.focus.base import (ExplorationIntent, FocusResult,
                                         PlanAnchor)
from adverge.sentinel.focus.exploration_preservation import is_safe_proposal
from adverge.sentinel.focus.intent import (detect_from_file,
                                           detect_from_reasoning,
                                           detect_from_steer)
from adverge.sentinel.focus.rsi_templates import (propose_rsi_adjustments,
                                                  summarize_redirect_effectiveness)
from adverge.sentinel.focus.signals import FocusDriftSignal, FocusTangentSignal


def test_focus_result_is_self_describing_and_bounded():
    result = FocusResult("focus.drift", "ALIGNED", "none")
    assert result.as_dict()["signal_id"] == "focus.drift"
    with pytest.raises(ValueError):
        FocusResult("x", "CONFUSED", "none")
    with pytest.raises(ValueError):
        FocusResult("x", "DRIFTED", "redirect", advisory=True)
    with pytest.raises(ValueError):
        FocusResult("x", "ALIGNED", "none", similarity=1.5)


def test_anchor_similarity_uses_terms():
    anchor = PlanAnchor(frozenset({"parser", "tests"}))
    assert anchor.similarity("add parser tests") == 1.0
    assert anchor.similarity("redecorate kitchen") == 0.0
    with pytest.raises(ValueError):
        PlanAnchor(frozenset())


def test_drift_signal_redirects_only_after_a_sustained_window():
    anchor = PlanAnchor(frozenset({"parser"}))
    quiet = FocusDriftSignal().observe(["parser work"], anchor)
    assert quiet.state == "ALIGNED" and quiet.action == "none"
    drifted = FocusDriftSignal().observe(["kitchen", "office", "garden"], anchor,
                                         config={"sentinel": {"focus": {"drift_window": 2}}})
    assert drifted.state == "DRIFTED" and drifted.action == "redirect"
    assert drifted.sustained_events == 3


def test_declared_exploration_exempts_drift():
    anchor = PlanAnchor(frozenset({"parser"}))
    intent = ExplorationIntent("spike on a new grammar", event_index=0, ttl_events=5)
    result = FocusDriftSignal().observe(["kitchen", "office", "garden"], anchor, intent)
    assert result.state == "ALIGNED" and result.evidence["exempted_by"]


def test_tangent_logs_without_redirecting():
    anchor = PlanAnchor(frozenset({"parser", "tests", "lexer"}))
    result = FocusTangentSignal().observe(["parser work only"], anchor)
    assert result.state == "TANGENTIAL" and result.action == "log"
    assert FocusTangentSignal().observe(["parser tests lexer"], anchor).action == "none"


def test_intent_detection_from_text_file_and_steer(tmp_path):
    assert detect_from_reasoning("exploring alternate grammar", 2) is not None
    assert detect_from_reasoning("normal work", 2) is None
    (tmp_path / "EXPLORATION.md").write_text("exploration: benchmark spike")
    assert detect_from_file(tmp_path, 0) is not None
    assert detect_from_file(tmp_path / "missing", 0) is None
    assert detect_from_steer({"message": "exploring options"}, 1) is not None


def test_proposal_safety_and_escape_refusal(tmp_path):
    ok, reason = is_safe_proposal({"path": "a.py", "rationale": "keeps tests"},
                                  {"workspace": str(tmp_path)})
    assert ok is True and reason
    refused, why = is_safe_proposal({}, {})
    assert refused is False and why
    escape, _ = is_safe_proposal({"path": "../x.py", "rationale": "y"},
                                 {"workspace": str(tmp_path)})
    assert escape is False


def test_rsi_templates_need_samples(tmp_path):
    log = tmp_path / "discovery.jsonl"
    assert summarize_redirect_effectiveness(log)["observed"] is False
    assert propose_rsi_adjustments(log, {}) == []
    rows = [{"kind": "focus_redirect", "realigned": index % 2 == 0} for index in range(4)]
    log.write_text("".join(json.dumps(row) + "\n" for row in rows))
    summary = summarize_redirect_effectiveness(log)
    assert summary["redirects"] == 4 and summary["rate"] == 0.5
    assert propose_rsi_adjustments(log, {}) == []


def test_dormant_hook_appends_and_fails_open(tmp_path):
    assert prune_to_dormant(task_id="t1", task_dir=tmp_path, agent_id="a",
                            event_index=1, branch_text="alternate",
                            branch_content_path="x", task_category="code",
                            plan_anchor_keywords=frozenset({"parser"}),
                            dormant_reason="nonwinner", decision_chain=["c1"]) is True
    stored = (tmp_path / "dormant" / "pool.jsonl").read_text().splitlines()
    assert json.loads(stored[0])["path_id"] == "t1:a:1:nonwinner"
    assert prune_to_dormant(task_id="t1", task_dir=tmp_path, agent_id="a",
                            event_index=2, branch_text="x",
                            branch_content_path="x", task_category="code",
                            plan_anchor_keywords=frozenset(),
                            dormant_reason="x", decision_chain=[]) is True
    assert prune_to_dormant.__defaults__ is None
