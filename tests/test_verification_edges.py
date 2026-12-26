"""Edge branches in the graders, validators, SSE framing, and trace builder.

These tests exist because a coverage audit showed the branches below never ran.
They assert failure behaviour, not just the happy path: an abstain must not
become an allow, and a malformed frame must be skipped, not guessed.
"""
from __future__ import annotations

import json

import pytest

from adverge.decisions.primitives import DecisionKind
from adverge.telemetry.sse import encode, encode_batch, heartbeat, parse
from adverge.trace.builder import Span, build, from_file
from adverge.validators.base import Finding, Report, Validator
from adverge.verification.dynamic_grader import grade as dynamic_grade
from adverge.verification.dynamic_grader import select
from adverge.verification.reference import Case, from_pairs, grade as reference_grade, matches
from adverge.verification.test_grader import grade_metrics, grade_verification_file

GOOD = {"pytest": 0, "coverage_line": 0.9, "coverage_branch": 0.8,
        "canary_all_failed": True}


# ---- dynamic grader -------------------------------------------------------
def test_dynamic_grader_selects_by_suffix():
    assert select("a.py")["grader"] == "test_suite"
    assert select("data.json")["grader"] == "reference"
    chosen = select("notes.txt")
    assert chosen["grader"] == "abstain" and ".txt" in chosen["reason"]


def test_dynamic_grader_abstains_without_evidence():
    assert dynamic_grade("a.py").kind == DecisionKind.ABSTAIN
    assert dynamic_grade("data.json").kind == DecisionKind.ABSTAIN
    assert dynamic_grade("notes.txt").kind == DecisionKind.ABSTAIN


def test_dynamic_grader_delegates_and_reports_failures():
    assert dynamic_grade("a.py", GOOD).kind == DecisionKind.ALLOW
    assert dynamic_grade("a.py", dict(GOOD, pytest=1)).kind == DecisionKind.DENY
    passing = [Case("c1", 1, 1)]
    report = dynamic_grade("data.json", cases=passing)
    assert report.kind == DecisionKind.ALLOW
    failing = [Case("c1", 1, 2)]
    denied = dynamic_grade("data.json", cases=failing)
    assert denied.kind == DecisionKind.DENY and "failed" in denied.reason


# ---- test grader ----------------------------------------------------------
def test_test_grader_abstains_on_incomplete_evidence():
    verdict = grade_metrics({"pytest": 0})
    assert verdict.kind == DecisionKind.ABSTAIN
    assert "incomplete" in verdict.reason


def test_test_grader_names_every_failure():
    bad = {"pytest": 1, "coverage_line": 0.1, "coverage_branch": 0.1,
           "canary_all_failed": False, "mypy_exit": 2, "ruff_exit": 3}
    verdict = grade_metrics(bad)
    assert verdict.kind == DecisionKind.DENY
    for needle in ("pytest exit 1", "line coverage", "branch coverage",
                   "canary", "mypy_exit exit 2", "ruff_exit exit 3"):
        assert needle in verdict.reason
    assert 0.0 < verdict.confidence < 1.0


def test_test_grader_canary_is_optional_and_file_loader():
    assert grade_metrics(dict(GOOD, canary_all_failed=False),
                         require_canary=False).kind == DecisionKind.ALLOW
    assert grade_verification_file("/definitely/missing.json") is None
    (pytest_path := __import__("pathlib").Path(__file__).with_name("_verdict.json"))
    pytest_path.write_text(json.dumps(GOOD))
    try:
        assert grade_verification_file(pytest_path).kind == DecisionKind.ALLOW
    finally:
        pytest_path.unlink()


# ---- reference grader -----------------------------------------------------
def test_reference_matching_rules():
    assert matches(1, 1.0) is True
    assert matches(1.0, 1.05, tolerance=0.1) is True
    assert matches(1.0, 1.5, tolerance=0.1) is False
    assert matches("a", "a") is True
    assert matches("a", "b") is False


def test_reference_grade_handles_failure_and_empty_sets():
    cases = [Case("ok", 1, 1), Case("bad", 2, 3)]
    report = reference_grade(cases)
    assert report["ok"] is False and report["pass_rate"] == 0.5
    assert report["failed"][0]["case"] == "bad"
    assert reference_grade([])["ok"] is False
    tolerant = reference_grade([Case("c", 1.0, 1.05, 0.1)], required_pass_rate=1.0)
    assert tolerant["ok"] is True
    with pytest.raises(ValueError):
        from_pairs([("too-few", 1)])
    assert from_pairs([("c", 1, 1, 0.2)])[0].tolerance == 0.2


# ---- validators -----------------------------------------------------------
def test_finding_and_report_contract():
    with pytest.raises(ValueError):
        Finding("r", "m", severity="fatal")
    finding = Finding("r", "m", severity="error", line=3, path="a.py")
    assert finding.as_dict()["severity"] == "error"
    report = Report(findings=[finding, Finding("i", "m", severity="info")],
                    checked=["a.py"], skipped=["b.bin"])
    assert report.ok is False
    counts = report.as_dict()["counts"]
    assert counts == {"info": 1, "warning": 0, "error": 1}
    assert Report([Finding("i", "m", severity="warning")]).ok is True


def test_validator_suffix_filter_and_abstract_check(tmp_path):
    class PyValidator(Validator):
        name = "py"
        suffixes = (".py",)

    validator = PyValidator()
    assert validator.applies(tmp_path / "a.py") is True
    assert validator.applies(tmp_path / "a.md") is False
    assert Validator().applies(tmp_path / "anything.bin") is True
    with pytest.raises(NotImplementedError):
        validator.check(tmp_path / "a.py", "")


# ---- SSE ------------------------------------------------------------------
def test_sse_encode_and_parse_round_trip():
    frame = encode({"a": 1}, seq=7, event="tick")
    assert frame.startswith("id: 7\nevent: tick\ndata: ")
    assert frame.endswith("\n\n")
    assert parse(frame)[0] == {"a": 1, "seq": 7, "event": "tick"}
    assert parse(heartbeat())[0]["type"] == "heartbeat"


def test_sse_batch_sequence_and_malformed_frames():
    batch = encode_batch([{"n": 1}, {"n": 2}], start=5)
    assert [event["seq"] for event in parse(batch)] == [5, 6]
    assert parse("data: not-json\n\n") == []
    assert parse("event: x\n\n") == []
    assert parse("data: {\"n\": 1}\nid: not-a-number\n\n")[0] == {"n": 1}


# ---- trace builder --------------------------------------------------------
def test_trace_spans_merge_consecutive_nodes():
    trace = build([{"node": "a", "seq": 1, "type": "start"},
                   {"node": "a", "seq": 2, "type": "end"},
                   {"node": "b", "seq": 3, "type": "start"}])
    assert trace.events == 3 and len(trace.spans) == 2
    assert trace.spans[0].start_seq == 1 and trace.spans[0].end_seq == 2
    summary = trace.summary()
    assert summary["nodes"] == ["a", "b"] and summary["by_kind"]["start"] == 2
    assert trace.to_dict()["spans"][0]["events"] == 2


def test_empty_span_properties_and_file_loading(tmp_path):
    span = Span("empty")
    assert (span.start_seq, span.end_seq, span.kind) == (0, 0, "")
    assert build([]).summary()["spans"] == 0
    assert from_file(tmp_path / "missing.jsonl").events == 0
    log = tmp_path / "log.jsonl"
    log.write_text('{"node": "a"}\nnot json\n{"node": "b"}\n')
    assert from_file(log).events == 2
