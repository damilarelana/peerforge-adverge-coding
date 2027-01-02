"""Subsystem contracts: constraints, compaction, health, files, tools, counterexamples."""
from __future__ import annotations

import pytest

from adverge.subsystems.constraint_preserver import (Constraint, ConstraintSet,
                                                    check_preserved,
                                                    require_preserved)
from adverge.subsystems.context_compressor import (Block, CompressionError,
                                                   compress)
from adverge.subsystems.counterexample_generators import from_signature, generate
from adverge.subsystems.counterexample_router import CounterexampleRouter, classify, route
from adverge.subsystems.counterexample_validator import evaluate, run_case, validate_case
from adverge.subsystems.file_broker import BrokerError, FileBroker
from adverge.subsystems.health_checker import HealthChecker
from adverge.subsystems.post_tool_hooks import apply as apply_hooks
from adverge.subsystems.read_tool import read
from adverge.subsystems.tool_repair import RepairError, repair, repair_or_raise
from adverge.subsystems.write_tool import WriteRefused, WriteTool


def test_constraints_survive_compaction():
    constraints = ConstraintSet()
    constraints.add(Constraint("CONST-1", "no network", owner="ops", check="T-1"))
    constraints.add(Constraint("CONST-2", "budget 3 USD", expires_at="2999-01-01",
                               check="T-2"))
    assert constraints.verify()["ok"] is True
    assert check_preserved(constraints.constraints, "CONST-1 and CONST-2")["ok"]
    lost = check_preserved(constraints.constraints, "CONST-1 only")
    assert lost["lost"] == ["CONST-2"]
    with pytest.raises(ValueError):
        require_preserved(constraints.constraints, "CONST-1 only")
    with pytest.raises(ValueError):
        constraints.add(Constraint("CONST-1", "duplicate"))
    with pytest.raises(ValueError):
        Constraint("bad-id", "x")


def test_compression_never_drops_must_keep():
    blocks = [Block("rules", "rule " * 20, must_keep=True),
              Block("notes", "note " * 100, relevance=0.9),
              Block("old", "old " * 10, relevance=0.1)]
    result = compress(blocks, budget_tokens=120)
    assert "rules" in result.kept
    assert result.dropped
    assert result.tokens <= 120
    with pytest.raises(CompressionError):
        compress([Block("big", "x" * 4000, must_keep=True)], budget_tokens=10)


def test_health_checker_opens_and_falls_back():
    checker = HealthChecker(failure_threshold=2, cooldown_seconds=3600,
                            clock=lambda: 0)
    assert checker.healthy("a")
    checker.record("a", False, kind="timeout", now=0)
    checker.record("a", False, kind="timeout", now=0)
    assert checker.healthy("a", now=0) is False
    assert checker.fallback(["a", "b"], now=0) == "b"
    assert checker.fallback(["a"], now=0) is None
    checker.record("a", True, now=0)
    assert checker.healthy("a", now=0) is True
    assert checker.snapshot()["a"]["by_kind"]["timeout"] == 2


def test_file_broker_records_and_verifies(tmp_path):
    broker = FileBroker(tmp_path / "root", ledger=tmp_path / "broker.jsonl")
    record = broker.write("a.txt", "hello", actor="test")
    assert record["after"] == record["after"]
    assert broker.verify(tmp_path / "root" / "a.txt")["ok"] is True
    (tmp_path / "root" / "a.txt").write_text("tampered")
    assert broker.verify(tmp_path / "root" / "a.txt")["ok"] is False
    assert broker.read("missing.txt")["outcome"] == "UNREADABLE"
    with pytest.raises(BrokerError):
        broker.write(tmp_path / "outside.txt", "x")


def test_read_tool_distinguishes_outcomes(tmp_path):
    empty = tmp_path / "empty.txt"
    empty.write_text("")
    assert read(empty)["outcome"] == "SUCCESS_EMPTY"
    assert read(tmp_path / "missing")["outcome"] == "UNREADABLE"
    big = tmp_path / "big.txt"
    big.write_text("line\n" * 100)
    partial = read(big, max_lines=10)
    assert partial["outcome"] == "PARTIAL" and partial["truncated"] is True


def test_write_tool_requires_a_read_first(tmp_path):
    tool = WriteTool()
    target = tmp_path / "file.txt"
    tool.create(target, "one")
    with pytest.raises(WriteRefused):
        tool.write(target, "two")
    ticket = tool.read(target)
    tool.write(target, "two", token=ticket["token"])
    assert target.read_text() == "two"
    with pytest.raises(WriteRefused):
        tool.create(target, "three")
    assert len(tool.history()) == 2


def test_tool_repair_coerces_and_refuses():
    schema = {"required": ["count"],
              "properties": {"count": {"type": "integer", "minimum": 1},
                             "flag": {"type": "boolean", "default": False}}}
    report = repair({"count": "5"}, schema)
    assert report["ok"] is True and report["arguments"]["count"] == 5
    assert report["arguments"]["flag"] is False
    clamped = repair({"count": 0}, schema)
    assert clamped["arguments"]["count"] == 1
    assert repair({}, schema)["ok"] is False
    with pytest.raises(RepairError):
        repair_or_raise({}, schema)


def test_post_tool_hooks_are_idempotent():
    text = "\x1b[31mred\x1b[0m\n\n\n\ndup\ndup\n"
    first = apply_hooks(text, ["strip_ansi", "collapse_blank_lines", "dedupe_lines"])
    second = apply_hooks(first["text"], ["strip_ansi", "collapse_blank_lines", "dedupe_lines"])
    assert first["text"] == second["text"]
    truncated = apply_hooks("x" * 50, [], max_chars=10)
    assert "truncated" in truncated["text"]


def test_counterexample_generation_and_routing():
    cases = generate([{"name": "n", "type": "int", "default": 5},
                      {"name": "s", "type": "str", "default": "x"}], limit=6)
    assert len(cases) == 6
    kinds = {classify(case) for case in cases}
    assert kinds
    groups = route(cases)
    assert sum(len(rows) for rows in groups.values()) == len(cases)
    assert from_signature(["count"], limit=2)
    with pytest.raises(ValueError):
        generate([{"name": "n"}], limit=0)


def test_counterexample_validation_proves_failures():
    case = {"args": {"n": -1}, "reason": "negative", "value": -1}
    assert validate_case(case) == []

    def reject(n):
        if n < 0:
            raise ValueError("negative")
        return n

    proved = run_case(case, reject)
    assert proved.proved_failure is True
    accepted = run_case(case, lambda n: n)
    assert accepted.outcome == "PASSED_UNEXPECTEDLY"
    report = evaluate([proved, accepted])
    assert report["ok"] is False and report["proved"] == 1
    invalid = run_case({"args": [], "reason": "x"}, reject)
    assert invalid.outcome == "INVALID_CASE"


def test_counterexample_router_dispatches_by_kind():
    router = CounterexampleRouter({"general": lambda case: "checked"})
    cases = [{"value": "", "reason": "empty"},
             {"value": -1, "reason": "boundary"}]
    report = router.dispatch(cases)
    assert report["routed"] == 2
    assert report["groups"]["empty"] == 1
    assert report["groups"]["boundary"] == 1
    with pytest.raises(ValueError):
        router.register("unknown", lambda case: None)