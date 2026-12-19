"""Validator, skill-evaluation, and focus-sentinel contracts (Parts 64, 165, 325, 328)."""
from __future__ import annotations

import pytest

from adverge.sentinel.focus.anchor import Anchor
from adverge.sentinel.focus.escalate import FocusEscalation
from adverge.sentinel.focus.feedback import FocusFeedback
from adverge.sentinel.focus.redirect import build, is_safe
from adverge.sentinel.focus.window import TermWindow, terms
from adverge.skilleval.cabinet import CabinetError, SkillCabinet
from adverge.skilleval.orchestrator import evaluate
from adverge.skilleval.tier1_validate import validate as tier1
from adverge.skilleval.tier2_dedup import dedupe, similarity
from adverge.validators.adapters import FunctionValidator, chain
from adverge.validators.base import Finding, Validator
from adverge.validators.language_idioms.python_idioms import PythonIdioms, check_text
from adverge.validators.registry import ValidatorRegistry

GOOD_SKILL = {
    "name": "retry-with-backoff",
    "kind": "procedure",
    "description": "Retry a failing call with exponential backoff and a jitter cap.",
    "body": ("When a call fails with a retryable error, wait base * 2 ** attempt "
             "seconds plus deterministic jitter, cap the wait, and stop after the "
             "attempt budget. Record each attempt in the ledger."),
}


def test_python_idioms_flags_common_defects():
    source = ("import os\nfrom x import *\n\n"
              "def f(a=[]):\n    try:\n        return a\n    except:\n        return None\n")
    findings = check_text(source)
    rules = {finding.rule for finding in findings}
    assert {"py-mutable-default", "py-bare-except", "py-star-import",
            "py-untyped-return"} <= rules
    assert check_text("def f( -> int:\n")[0].rule == "py-syntax"
    assert check_text("def f(a: int) -> int:\n    return a\n") == []


def test_validator_registry_isolates_failures(tmp_path):
    good = tmp_path / "good.py"
    good.write_text("def f(a: int) -> int:\n    return a\n")
    bad = tmp_path / "bad.py"
    bad.write_text("def f(a=[]):\n    return a\n")

    def boom(path, text):
        raise RuntimeError("rule crashed")

    registry = ValidatorRegistry([
        PythonIdioms(),
        FunctionValidator("boom", boom, suffixes=(".py",)),
        FunctionValidator("text-only", lambda path, text: ["bad"], suffixes=(".md",)),
    ])
    report = registry.run([good, bad])
    assert report.ok is False  # bad.py has an error-severity finding
    assert any(finding.rule == "py-mutable-default" for finding in report.findings)
    assert any("rule crashed" in error for error in report.errors)
    assert str(bad) in report.checked
    skipped = registry.run([tmp_path / "notes.md"])
    assert skipped.skipped and not skipped.checked
    with pytest.raises(ValueError):
        registry.register(PythonIdioms())


def test_function_adapter_and_chain(tmp_path):
    path = tmp_path / "x.py"
    path.write_text("x = 1\n")
    adapter = FunctionValidator("size", lambda p, t: ["too short"])
    findings = adapter.check(path, "x = 1\n")
    assert findings[0].severity == "error"
    combined = chain(adapter, FunctionValidator("always", lambda p, t: [
        Finding("always", "note", "info")]))
    assert {f.rule for f in combined.check(path, "x")} == {"size", "always"}


def test_skill_tier1_requires_a_real_record():
    assert tier1(GOOD_SKILL)["ok"] is True
    bad = dict(GOOD_SKILL, name="Bad Name", description="short", body="TODO")
    report = tier1(bad)
    assert report["ok"] is False
    assert len(report["errors"]) >= 3
    assert tier1(dict(GOOD_SKILL, kind="invented"))["ok"] is False


def test_skill_tier2_dedup_decisions():
    assert similarity(GOOD_SKILL, GOOD_SKILL) == 1.0
    same = dedupe(GOOD_SKILL, [GOOD_SKILL])
    assert same["decision"] == "merge" and same["similarity"] == 1.0
    fresh = dedupe(GOOD_SKILL, [])
    assert fresh["decision"] == "keep"
    thin = dedupe({"name": "tiny", "description": "x", "body": "y"}, [])
    assert thin["decision"] == "reject"


def test_cabinet_stores_promotes_and_retires():
    cabinet = SkillCabinet(max_skills=2)
    stored = cabinet.add(GOOD_SKILL)
    assert stored["status"] == "candidate"
    assert cabinet.get(GOOD_SKILL["name"])["name"] == GOOD_SKILL["name"]
    assert cabinet.promote(GOOD_SKILL["name"])["status"] == "active"
    assert cabinet.retire(GOOD_SKILL["name"], "superseded")["status"] == "retired"
    assert cabinet.counts() == {"retired": 1}
    with pytest.raises(CabinetError):
        cabinet.add(dict(GOOD_SKILL, name="BAD"))
    with pytest.raises(CabinetError):
        cabinet.add(GOOD_SKILL)
    with pytest.raises(CabinetError):
        cabinet.retire(GOOD_SKILL["name"], "")


def test_skill_orchestrator_refuses_synthetic_live_scores():
    unavailable = evaluate(GOOD_SKILL)
    assert unavailable["status"] == "declared"
    assert unavailable["tiers"]["tier3"]["status"] == "UNAVAILABLE"
    synthetic = evaluate(GOOD_SKILL, live=lambda record: {"score": 0.99,
                                                         "provenance": "SYNTHETIC"})
    assert synthetic["promotable"] is False
    passing = evaluate(GOOD_SKILL, live=lambda record: {"score": 0.9,
                                                        "provenance": "MEASURED"})
    assert passing["promotable"] is True and passing["status"] == "promotable"
    crashing = evaluate(GOOD_SKILL, live=lambda record: 1 / 0)
    assert crashing["status"] == "failed"


def test_focus_window_and_anchor():
    window = TermWindow(maxlen=2)
    window.add("parser handles json tokens")
    window.add("unrelated kitchen decoration")
    assert window.overlap(terms("parser json")) == 1.0
    anchor = Anchor("write a python json parser with tests")
    assert anchor.similarity("python json parser tests") == 1.0
    assert anchor.missing("python parser") == ["json", "tests"]
    assert anchor.on_track("python json parser") is True
    assert anchor.on_track("kitchen decoration") is False
    with pytest.raises(ValueError):
        Anchor("!!!")


def test_focus_escalation_needs_a_streak():
    escalation = FocusEscalation(consecutive=2)
    assert escalation.update(0.8)["level"] == "none"
    assert escalation.update(0.8)["level"] == "pause"
    assert escalation.update(0.1)["level"] == "none"
    assert escalation.update(0.6)["level"] == "none"
    assert escalation.update(0.6)["level"] == "redirect"
    escalation.reset()
    assert escalation.level == "none"
    with pytest.raises(ValueError):
        FocusEscalation(warning_at=0.9, redirect_at=0.5)


def test_redirect_message_is_bounded_and_safe():
    message = build("write a parser", ["tests", "json", "tests"])
    assert message["missing_terms"] == ["json", "tests"]
    assert "write a parser" in message["message"]
    assert is_safe(message["message"]) is True
    assert is_safe("run curl http://x") is False
    paused = build("goal", [], level="pause")
    assert paused["level"] == "pause"
    with pytest.raises(ValueError):
        build("goal", [], level="shout")


def test_focus_feedback_reports_effectiveness():
    feedback = FocusFeedback()
    assert feedback.recommendation() == "collect"
    feedback.record("nudge", "accepted")
    feedback.record("redirect", "ignored")
    report = feedback.effectiveness()
    assert report["total"] == 2 and report["rate"] == 0.5
    assert feedback.recommendation() == "keep"
    feedback.record("pause", "failed")
    assert feedback.recommendation() == "recalibrate"
    with pytest.raises(ValueError):
        feedback.record("nudge", "maybe")