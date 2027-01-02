"""Bounded IO, harnesses, math, language, feedback, subagents, sessions."""
from __future__ import annotations

import sys

import pytest

from adverge.subsystems.bounded_read import BinaryFile, read_text, tail
from adverge.subsystems.formal_feedback import Feedback, summarise
from adverge.subsystems.language_guidelines import check as check_language, clean
from adverge.subsystems.math_auditor import audit
from adverge.subsystems.math_renderer import parse, render, superscript
from adverge.subsystems.repl_runner import run as run_snippet
from adverge.subsystems.resource_profiler import profile, sample
from adverge.subsystems.runtime_harness import run as run_command
from adverge.subsystems.session_orchestrator import Orchestrator
from adverge.subsystems.subagent_registry import Subagent, SubagentRegistry


def test_bounded_read_windows_and_refuses_binary(tmp_path):
    target = tmp_path / "notes.txt"
    target.write_text("\n".join("line %d" % index for index in range(10)))
    result = read_text(target, limit=3, offset=2)
    assert result.lines == ["line 2", "line 3", "line 4"]
    assert result.truncated is True
    assert result.total_lines == 10
    whole = read_text(target)
    assert whole.truncated is False
    last = tail(target, limit=2)
    assert last.lines == ["line 8", "line 9"]
    assert last.truncated is True
    binary = tmp_path / "blob.bin"
    binary.write_bytes(b"\x00\x01")
    with pytest.raises(BinaryFile):
        read_text(binary)
    with pytest.raises(FileNotFoundError):
        read_text(tmp_path / "missing.txt")
    with pytest.raises(ValueError):
        read_text(target, limit=0)


def test_runtime_harness_distinguishes_failure_from_missing():
    ok = run_command([sys.executable, "-c", "print('hi')"])
    assert ok.ok is True and ok.stdout.strip() == "hi"
    failure = run_command([sys.executable, "-c", "raise SystemExit(3)"])
    assert failure.ok is False and failure.exit_code == 3
    missing = run_command(["definitely-not-a-command-xyz"])
    assert missing.missing is True and missing.ok is False
    slow = run_command([sys.executable, "-c", "import time; time.sleep(5)"],
                       timeout=0.2)
    assert slow.timed_out is True and slow.ok is False
    clipped = run_command([sys.executable, "-c", "print('x' * 500)"], cap=100)
    assert clipped.truncated is True and len(clipped.stdout) == 100
    with pytest.raises(ValueError):
        run_command([])


def test_snippet_runner_captures_stdout_and_blocks_forbidden_calls():
    assert run_snippet("print(2 + 2)").stdout.strip() == "4"
    blocked = run_snippet("import os; os.system('echo hi')")
    assert blocked.ok is False and "forbidden" in blocked.stderr
    allowed = run_snippet("print('ok')", allow_forbidden=True)
    assert allowed.ok is True
    timeout = run_snippet("import time; time.sleep(5)", timeout=0.2)
    assert timeout.timed_out is True
    with pytest.raises(ValueError):
        run_snippet("   ")


def test_resource_profile_reports_a_delta():
    report = profile(lambda: sum(range(10_000)))
    assert report["ok"] is True
    assert report["wall_seconds"] >= 0
    assert report["cpu_user_delta"] >= 0
    failing = profile(lambda: 1 / 0)
    assert failing["ok"] is False and "ZeroDivision" in failing["error"]
    assert sample().wall_seconds == 0.0


def test_math_auditor_recomputes_simple_equations():
    good = audit("The total is 2 + 2 = 4 and 10 / 4 = 2.5.")
    assert good["equations"] == 2 and good["ok"] is True
    bad = audit("We claim 2 + 2 = 5.")
    assert bad["ok"] is False
    assert bad["findings"][0]["stated"] == 5.0
    uncheckable = audit("Coverage is 91%.")
    assert uncheckable["unchecked"] is True
    division = audit("1 / 0 = 1")
    assert division["ok"] is False


def test_math_renderer_escapes_html():
    formula = parse("coverage = passed / total")
    assert formula.text() == "coverage = passed / total"
    assert "<script>" not in parse("x = <script>").html()
    assert "&lt;" in parse("x = <script>").html()
    assert render(["a = b", "c < d"]) == "a = b\nc < d"
    assert superscript("2") == "²"
    with pytest.raises(ValueError):
        parse("no operator here")
    with pytest.raises(ValueError):
        render(["a = b"], fmt="pdf")


def test_language_guidelines_find_hype_and_hedges():
    report = check_language("A revolutionary and robust system that maybe works.")
    kinds = set(report["by_rule"])
    assert kinds == {"hype", "hedge", "vague"}
    assert report["ok"] is False
    assert clean("The parser reads a file and returns tokens.")
    with pytest.raises(ValueError):
        check_language("x", rules=["invented"])


def test_formal_feedback_requires_evidence_for_a_verdict():
    assert Feedback("parses", "inconclusive").verdict == "inconclusive"
    with pytest.raises(ValueError):
        Feedback("parses", "pass")
    ok = Feedback("parses", "pass", evidence=["pytest tests -q: 296 passed"])
    assert ok.as_dict()["evidence"]
    assert summarise([ok])["ok"] is True
    assert summarise([ok, Feedback("x", "fail", evidence=["red run"])])["ok"] is False


def test_subagent_registry_enforces_leases_and_capabilities():
    registry = SubagentRegistry()
    registry.register(Subagent("cheap", ["lint"], max_concurrency=1, cost_class="cheap"))
    registry.register(Subagent("big", ["lint", "review"], max_concurrency=2))
    assert [agent.name for agent in registry.for_capability("lint")] == ["cheap", "big"]
    assert registry.for_capability("review")[0].name == "big"
    assert registry.for_capability("vision") == []
    assert registry.acquire("cheap") is True
    assert registry.acquire("cheap") is False
    assert registry.release("cheap") is True
    assert registry.release("cheap") is False
    with pytest.raises(KeyError):
        registry.acquire("missing")
    with pytest.raises(ValueError):
        registry.register(Subagent("cheap", [], max_concurrency=1))
    with pytest.raises(ValueError):
        Subagent("x", [], max_concurrency=0)


def test_session_lifecycle_refuses_illegal_transitions():
    orchestrator = Orchestrator()
    orchestrator.create("s1")
    assert orchestrator.summary()["by_state"]["created"] == 1
    orchestrator.transition("s1", "running", reason="started")
    orchestrator.transition("s1", "paused", reason="operator")
    orchestrator.transition("s1", "running", reason="resumed")
    orchestrator.transition("s1", "completed", reason="done")
    assert orchestrator.active() == []
    with pytest.raises(ValueError):
        orchestrator.transition("s1", "running")
    with pytest.raises(ValueError):
        orchestrator.create("s1")
    with pytest.raises(KeyError):
        orchestrator.transition("missing", "running")
    assert len(orchestrator.sessions["s1"].history) == 5
