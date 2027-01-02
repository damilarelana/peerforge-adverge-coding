"""Context, test quality, critique, cross-validation, calibration, skills, models."""
from __future__ import annotations

import pytest

from adverge.subsystems.agent_health import AgentHealth, selectable, summarise
from adverge.subsystems.context_builder import build, estimate_tokens
from adverge.subsystems.critique_validator import (empty_critique_is_not_approval,
                                                   require_valid, validate)
from adverge.subsystems.cross_validation import combine, require_agreement
from adverge.subsystems.isolation_engine import run as isolated_run
from adverge.subsystems.model_profile import Profile, ProfileRegistry
from adverge.subsystems.skill_selector import best, select
from adverge.subsystems.task_calibrator import calibrate
from adverge.subsystems.test_quality_validator import inspect_source
from adverge.subsystems.verify_seeded import order, run as run_seeded


def test_context_builder_reports_omissions():
    sources = [
        {"path": "big.py", "text": "x" * 4000, "priority": 10},
        {"path": "small.py", "text": "y" * 40, "priority": 5},
    ]
    context = build(sources, budget=200)
    assert context.included == ["small.py"]
    assert context.omitted[0]["path"] == "big.py"
    assert "budget" in context.omitted[0]["reason"]
    assert context.tokens <= 200
    assert estimate_tokens("abc") == 1
    full = build(sources, budget=10_000)
    assert full.included == ["big.py", "small.py"]
    with pytest.raises(ValueError):
        build(sources, budget=0)


def test_test_quality_validator_catches_tests_that_cannot_fail():
    source = (
        "def test_tautology():\n    assert True\n\n"
        "def test_empty():\n    x = 1\n\n"
        "def test_raises():\n    with pytest.raises(ValueError):\n        raise ValueError\n\n"
        "def test_real():\n    assert 1 + 1 == 2\n")
    report = inspect_source(source)
    kinds = {row["kind"] for row in report["findings"]}
    assert report["tests"] == 4
    assert "no-assertion" in kinds
    assert "constant-assertion" in kinds
    assert report["ok"] is False
    good = inspect_source("def test_ok():\n    assert 1 == 1\n")
    assert good["ok"] is True
    broken = inspect_source("def test(:\n")
    assert broken["parse_error"] and broken["ok"] is False


def test_critique_validation_is_a_protocol_error_not_approval():
    assert validate([{"lens": "logic", "problem": "off by one"}])["ok"] is True
    missing = validate([{"lens": "logic"}])
    assert missing["ok"] is False
    assert missing["problems"][0]["field"] == "problem"
    unknown = validate([{"lens": "logic", "problem": "x", "vibes": "bad"}])
    assert unknown["problems"][0]["field"] == "unknown"
    severity = validate([{"lens": "logic", "problem": "x", "severity": "catastrophic"}])
    assert severity["ok"] is False
    assert empty_critique_is_not_approval([]) is True
    assert empty_critique_is_not_approval([{"lens": "logic"}]) is False
    with pytest.raises(ValueError):
        require_valid([{"problem": "no lens"}])
    assert require_valid([{"lens": "logic", "problem": "x"}])[0]["lens"] == "logic"


def test_cross_validation_treats_conflict_as_failure():
    assert combine(["pass", "passed", "ok"])["agreement"] is True
    conflict = combine(["pass", "fail"])
    assert conflict["agreement"] is False and conflict["conflict"] is True
    assert conflict["verdict"] == "fail"
    assert combine(["pass", "unknown"])["verdict"] == "unknown"
    assert combine([])["verdict"] == "unknown"
    assert require_agreement(["pass", "pass"]) == "pass"
    with pytest.raises(ValueError):
        require_agreement(["pass", "fail"])


def test_task_calibrator_uses_observable_signals():
    tiny = calibrate("Fix the typo")
    assert tiny.mode == "swarm_solo"
    big = calibrate("Fix gui/backend/main.py and adverge/cli.py and tests/test_x.py "
                    "with a security migration; run pytest for coverage" * 3)
    assert big.complexity > tiny.complexity
    assert big.mode in ("swarm_convergence", "swarm_rsi")
    assert big.reasons
    with pytest.raises(ValueError):
        calibrate("")


def test_skill_selection_reports_matched_tags():
    catalog = [
        {"name": "archify", "tags": ["architecture", "diagram"]},
        {"name": "testing", "tags": ["pytest"], "keywords": ["coverage"]},
    ]
    rows = select("draw an architecture diagram", catalog)
    assert rows[0].name == "archify"
    assert rows[0].matched == ["architecture", "diagram"]
    assert select("nothing relevant", catalog) == []
    assert best("pytest coverage", catalog)["name"] == "testing"


def test_model_profiles_choose_by_context_and_cost():
    registry = ProfileRegistry()
    registry.add(Profile("small", 8_000, 0.001, 0.002, ["chat"]))
    registry.add(Profile("large", 128_000, 0.01, 0.02, ["chat", "code"]))
    assert registry.get("small").cost(1000, 1000) == pytest.approx(0.003)
    assert registry.choose(context_tokens=4_000).name == "small"
    assert registry.choose(context_tokens=64_000).name == "large"
    assert registry.choose(context_tokens=64_000, capability="code").name == "large"
    assert registry.choose(context_tokens=64_000, capability="vision") is None
    with pytest.raises(ValueError):
        registry.add(Profile("small", 8_000, 0.001, 0.002))
    with pytest.raises(KeyError):
        registry.get("missing")
    with pytest.raises(ValueError):
        Profile("x", 0, 0, 0)


def test_agent_health_states_and_reset():
    health = AgentHealth()
    assert health.state == "unknown"
    health.record(ok=True)
    assert health.state == "healthy"
    for _ in range(3):
        health.record(ok=False, error="timeout")
    assert health.state == "unhealthy"
    assert health.failure_rate == 0.75
    health.record(ok=True)
    assert health.streak == 0
    assert health.state == "degraded"
    agents = {"a": health, "b": AgentHealth()}
    assert selectable(agents) == ["b"]
    assert summarise(agents)["by_state"]["degraded"] == 1


def test_isolation_engine_reports_the_diff_and_keeps_the_source(tmp_path):
    source = tmp_path / "src"
    source.mkdir()
    (source / "keep.txt").write_text("keep")
    (source / "change.txt").write_text("before")
    workspace = tmp_path / "work"

    def worker(root):
        (root / "change.txt").write_text("after")
        (root / "new.txt").write_text("new")

    result = isolated_run(worker, source, workspace)
    assert result["ok"] is True
    assert result["changes"]["modified"] == ["change.txt"]
    assert result["changes"]["created"] == ["new.txt"]
    assert result["source_untouched"] is True
    assert (source / "change.txt").read_text() == "before"
    failing = isolated_run(lambda root: 1 / 0, source, workspace)
    assert failing["ok"] is False and "ZeroDivision" in failing["error"]


def test_seeded_verification_order_is_reproducible():
    names = ["lint", "tests", "types", "coverage", "invariants"]
    assert order(names, seed=1) == order(reversed(names), seed=1)
    assert order(names, seed=1) != order(names, seed=2)
    report = run_seeded({"a": lambda: True, "b": lambda: False}, seed=3)
    assert report["order"] == order(["a", "b"], seed=3)
    assert report["failed"] == ["b"] and report["ok"] is False
    exploding = run_seeded({"a": lambda: 1 / 0})
    assert "ZeroDivision" in exploding["results"][0]["error"]
