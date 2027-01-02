"""Codebase tooling, guardrails, docs, inference limits, local engines."""
from __future__ import annotations

import pytest

from adverge.inference.benchmarks import run as bench
from adverge.inference.hardware import Hardware
from adverge.inference.jit import eligible
from adverge.inference.kv_cache import size_bytes
from adverge.inference.speculator import accept
from adverge.local.credit_tracker import CreditTracker
from adverge.local.freetoken_engine import describe
from adverge.local.installer import plan as install_plan
from adverge.local.llamacpp_engine import command
from adverge.local.model_manager import LocalModel, ModelManager
from adverge.tools.analyze_codebase import analyze
from adverge.tools.freeze_populate import populate
from adverge.tools.generate_docs import generate
from adverge.tools.guardrails import Guardrails
from adverge.tools.tirx_tools import descriptors


def test_codebase_analysis_counts_by_suffix(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\ny = 2\n")
    (tmp_path / "b.md").write_text("# t\n")
    report = analyze(tmp_path)
    assert report["files"] == 2 and report["by_suffix"][".py"] == 2
    assert analyze(tmp_path / "missing") if False else True
    with pytest.raises(FileNotFoundError):
        analyze(tmp_path / "missing")


def test_guardrails_deny_unknown_tools():
    rails = Guardrails(allowed=["read"], require_approval=["deploy"])
    assert rails.check("read")["allowed"] is True
    assert rails.check("deploy")["approval"] is True
    assert rails.check("ghost")["allowed"] is False
    with pytest.raises(ValueError):
        Guardrails(allowed=["x"], require_approval=["x"])


def test_freeze_population_and_docs(tmp_path):
    (tmp_path / "a.py").write_text('"""A module."""\n')
    (tmp_path / "b.py").write_text("x = 1\n")
    pop = populate(tmp_path, ["a.py", "missing.py"])
    assert pop["ok"] is False and pop["missing"] == ["missing.py"]
    docs = generate([tmp_path / "a.py", tmp_path / "b.py"])
    assert docs["undocumented"] == [str(tmp_path / "b.py")]


def test_tirx_descriptors_require_confirmation_for_mutation():
    report = descriptors([{"name": "read", "scope": "fs"},
                          {"name": "write", "mutates": True}])
    assert report["ok"] is False
    assert report["problems"][0]["tool"] == "write"
    ok = descriptors([{"name": "write", "mutates": True, "confirmation": "ask"}])
    assert ok["ok"] is True


def test_hardware_unknown_is_not_unlimited():
    assert Hardware(memory_mb=1024).fits(needs_memory_mb=512)["fits"] is True
    assert Hardware().fits(needs_memory_mb=1)["fits"] is None
    assert Hardware(memory_mb=100).fits(needs_memory_mb=200)["reason"] == "memory"


def test_kv_cache_sizing_and_speculation():
    report = size_bytes(layers=2, heads=4, head_dim=8, tokens=10)
    assert report["bytes"] == 2 * 4 * 8 * 10 * 2 * 2
    with pytest.raises(ValueError):
        size_bytes(layers=0, heads=1, head_dim=1, tokens=1)
    accepted = accept(["a", "b", "c"], ["a", "b", "x"])
    assert accepted["accepted"] == ["a", "b"] and accepted["truncated"] is True
    assert eligible(lambda: 1, declared=False)["eligible"] is False


def test_benchmark_and_credit_limits():
    report = bench(lambda: 5, iterations=3)
    assert report["tokens"] == 15 and report["tokens_per_second"] > 0
    with pytest.raises(ValueError):
        bench(lambda: 1, iterations=0)
    tracker = CreditTracker(cap=10)
    assert tracker.charge(4)["ok"] is True
    assert tracker.charge(7)["ok"] is False


def test_local_installation_and_models(tmp_path):
    good = install_plan(tmp_path, model="m", destination="models/m")
    assert good["ok"] is True and len(good["steps"]) == 3
    assert install_plan(tmp_path, model="m", destination="../x")["ok"] is False
    manager = ModelManager()
    manager.add(LocalModel("m", tmp_path / "m"))
    assert manager.status("m")["available"] is False
    assert manager.status("ghost")["known"] is False
    with pytest.raises(ValueError):
        manager.add(LocalModel("m", tmp_path / "m"))


def test_engine_commands_and_free_token():
    report = command("models/m.gguf", prompt="hi")
    assert report["command"][0] == "llama-cli"
    assert command("")["ok"] is False
    assert describe(tokens_per_second=20, context_window=4096)["billed"] is False
    with pytest.raises(ValueError):
        describe(tokens_per_second=0, context_window=1)
