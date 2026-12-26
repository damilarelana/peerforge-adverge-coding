"""Critique, referees, review convergence, verification, promotion, exploration."""
from __future__ import annotations

import pytest

from adverge.phases.adversarial_validation import validate as validate_claim
from adverge.phases.context_aware_referee import referee
from adverge.phases.convergent_review import ReviewState
from adverge.phases.explore import Unknown, plan as plan_probes
from adverge.phases.explore_unknowns import UnknownTracker
from adverge.phases.graphify_research import build as build_research_graph
from adverge.phases.hostile_referee import judge, strongest
from adverge.phases.multi_style_critique import critique
from adverge.phases.parallel_verify import run as run_checks
from adverge.phases.promote import evaluate
from adverge.phases.promote_builders import promote
from adverge.phases.research_wave import Task, plan as plan_waves
from adverge.phases.visual_check import check as check_visual, contrast


def test_multi_style_critique_names_lens_and_line():
    draft = "result = eval(user_input)\n# TODO: clean this up\n"
    report = critique(draft)
    assert report["clean"] is False
    lenses = {row["lens"] for row in report["objections"]}
    assert "security" in lenses and "clarity" in lenses
    assert report["lenses"]["security"] >= 1
    assert critique("def f(x):\n    return x\n")["clean"] is True
    with pytest.raises(ValueError):
        critique(draft, lenses=["invented"])


def test_hostile_referee_requires_verification():
    rejected = judge({}, [])
    assert rejected["verdict"] == "reject"
    assert "verification" in rejected["reason"]
    approved = judge({"drafts": [1], "verification": {"ok": True}},
                     [{"problem": "style", "severity": "low"}])
    assert approved["verdict"] == "approve"
    blocked = judge({"drafts": [1], "verification": {"ok": True}},
                    [{"problem": "leak", "severity": "high"}])
    assert blocked["verdict"] == "reject"
    assert strongest([{"severity": "low"}, {"severity": "high"}])["severity"] == "high"


def test_context_referee_drops_out_of_scope():
    report = referee([{"problem": "dark mode contrast", "severity": "high"},
                      {"problem": "auth token leak", "severity": "high"}],
                     in_scope=["auth"])
    assert len(report["kept"]) == 1
    assert report["dropped"][0]["reason"].startswith("outside declared scope")
    assert report["verdict"] == "reject"


def test_review_converges_when_nothing_new_blocks():
    state = ReviewState()
    first = state.observe(1, [{"problem": "p1", "severity": "high"}],
                          verification_ok=False)
    assert first["state"] == "open"
    second = state.observe(2, [{"problem": "p1", "severity": "low"}],
                           verification_ok=True)
    assert second["converged"] is True
    third = state.observe(3, [], verification_ok=True)
    assert third["converged"] is True
    assert state.summary()["rounds"] == 3


def test_parallel_verification_combines_failures():
    report = run_checks({"a": lambda: True, "b": lambda: False}, workers=2)
    assert report["failed"] == ["b"] and report["ok"] is False
    exploding = run_checks({"a": lambda: 1 / 0})
    assert "ZeroDivision" in exploding["results"][0]["error"]
    empty = run_checks([])
    assert empty["ok"] is False and empty["checks"] == 0, "no checks is a failed verification"


def test_promotion_gate_order():
    draft = {"id": "d1", "verification": {"ok": True}, "referee": {"verdict": "approve"},
             "objections": [{"problem": "x", "severity": "high"}],
             "critics": ["a", "b"]}
    gate = evaluate(draft)
    assert gate.allowed is False and gate.gate == "objections"
    draft["objections"] = []
    allowed = evaluate(draft)
    assert allowed.allowed is True and allowed.artifact["draft_id"] == "d1"
    assert evaluate({"verification": {"ok": False}}).gate == "verification"


def test_builder_promotion_manifest(tmp_path):
    (tmp_path / "out.py").write_text("print(1)\n")
    report = promote(tmp_path, ["out.py"])
    assert report["ok"] is True and report["count"] == 1
    assert report["files"]["out.py"]["bytes"] > 0
    missing = promote(tmp_path, ["ghost.py"])
    assert missing["ok"] is False and missing["problems"][0]["problem"] == "missing"
    escape = promote(tmp_path, ["../outside.py"])
    assert escape["problems"][0]["problem"] == "escapes the workspace"


def test_visual_check_measures_contrast_and_markup():
    good = check_visual("<div>hi</div>", foreground="#000000",
                        background="#ffffff", has_alt=True)
    assert good["ok"] is True and good["contrast"] == 21.0
    bad = check_visual("<script>x</script><img src=x onerror=alert(1)>",
                       foreground="#777777", background="#888888", has_alt=False)
    assert bad["safe"] is False
    assert any("contrast" in problem for problem in bad["problems"])
    assert contrast("#000000", "#ffffff") > contrast("#777777", "#888888")
    with pytest.raises(ValueError):
        contrast("black", "#fff")


def test_exploration_budget_reports_skipped():
    unknowns = [Unknown("u1", "why?", cost=2, impact=4),
                Unknown("u2", "how?", cost=3, impact=1)]
    report = plan_probes(unknowns, budget=2)
    assert [row["id"] for row in report["probes"]] == ["u1"]
    assert report["skipped"][0]["reason"] == "budget exhausted"
    assert report["complete"] is False
    with pytest.raises(ValueError):
        Unknown("x", "q", cost=0)


def test_unknown_tracker_requires_evidence():
    tracker = UnknownTracker()
    tracker.add("u1", "does it scale?")
    assert tracker.summary()["open"] == 1
    with pytest.raises(ValueError):
        tracker.close("u1", evidence="  ")
    tracker.close("u1", evidence="benchmark run 4 passed")
    assert tracker.summary()["closed_with_evidence"] == 1
    with pytest.raises(KeyError):
        tracker.close("missing", evidence="x")


def test_adversarial_validation_refutation_wins_ties():
    strong = validate_claim("it is safe", support=[{"detail": "looks fine"}],
                            refute=[{"strength": "strong", "detail": "leak in line 3"}])
    assert strong["verdict"] == "refuted"
    weak = validate_claim("it is safe", refute=[{"strength": "weak"}])
    assert weak["verdict"] == "inconclusive"
    assert validate_claim("x", support=[{"detail": "y"}])["verdict"] == "supported"
    assert validate_claim("x")["verdict"] == "inconclusive"


def test_research_graph_reports_cycles():
    report = build_research_graph([
        {"id": "a", "cites": ["b"]},
        {"id": "b", "cites": ["a"]},
    ])
    assert report["nodes"] == 2 and report["edges"] == 2
    assert report["ok"] is False and report["cycles"]
    clean = build_research_graph([{"id": "a", "cites": ["b"]}, {"id": "b"}])
    assert clean["ok"] is True


def test_research_waves_respect_dependencies():
    tasks = [Task("a"), Task("b", ["a"]), Task("c", ["b"]), Task("d")]
    report = plan_waves(tasks, width=2)
    assert report["waves"][0] == ["a", "d"]
    assert "b" in report["waves"][1]
    assert report["ok"] is True
    broken = plan_waves([Task("a", ["ghost"])])
    assert broken["ok"] is False
    cyclic = plan_waves([Task("a", ["b"]), Task("b", ["a"])])
    assert any(row["problem"] == "dependency cycle" for row in cyclic["problems"])
