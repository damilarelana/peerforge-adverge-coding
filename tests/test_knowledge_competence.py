"""Benchmark, consolidation, import, patterns, strategy, memory, claims, cost."""
from __future__ import annotations

import pytest

from adverge.competence.claim_audit import audit, summarise
from adverge.competence.confidence_card import build as build_card
from adverge.competence.cost_guard import CostGuard
from adverge.knowledge.benchmark import (Query, evaluate, precision_at_k,
                                         recall_at_k, reciprocal_rank)
from adverge.knowledge.consolidator import consolidate
from adverge.knowledge.gea_patterns import build as build_patterns, recommend
from adverge.knowledge.multi_state_memory import Entry, MultiStateMemory
from adverge.knowledge.source_import import import_directory
from adverge.knowledge.strategy_proposer import propose
from adverge.performance.bandwidth import effective, measure


def test_retrieval_benchmark_scores_ranked_results():
    ranked = ["a", "b", "c"]
    assert precision_at_k(ranked, {"b"}, 2) == 0.5
    assert recall_at_k(ranked, {"b", "z"}, 3) == 0.5
    assert reciprocal_rank(ranked, {"b"}) == 0.5
    assert reciprocal_rank(ranked, {"z"}) == 0.0
    queries = [Query("first", {"a"}), Query("second", {"z"})]
    report = evaluate(queries, lambda text: ["a", "b"])
    assert report["queries"] == 2
    assert report["precision"] == 0.25  # 1/2 for the first query, 0/2 for the second
    assert report["ok"] is False
    assert evaluate([], lambda text: [])["ok"] is False
    with pytest.raises(ValueError):
        Query("empty", set())


def test_consolidator_merges_near_duplicates():
    entries = [
        {"id": "old", "text": "retry with exponential backoff", "tags": ["a"],
         "updated_at": "2026-01-01"},
        {"id": "new", "text": "retry with exponential backoff now", "tags": ["b"],
         "updated_at": "2026-02-01"},
        {"id": "other", "text": "parser grammar rules", "tags": ["c"],
         "updated_at": "2026-01-15"},
    ]
    report = consolidate(entries, threshold=0.6)
    assert report["before"] == 3 and report["after"] == 2
    survivor = next(row for row in report["entries"] if row["id"] == "new")
    assert survivor["tags"] == ["a", "b"]
    assert report["merged"][0]["from"] == "old"
    with pytest.raises(ValueError):
        consolidate(entries, threshold=0)


def test_directory_import_reports_added_and_skipped(tmp_path):
    from adverge.knowledge.source_store import SourceStore

    (tmp_path / "a.md").write_text("# A\n\ndef parse(x):\n    return x\n")
    (tmp_path / "empty.txt").write_text("   ")
    (tmp_path / "notes.bin").write_bytes(b"\x00\x01")
    # Isolated store: the default store persists in the tree and would dedupe
    # this content against an earlier run, making the test non-hermetic.
    report = import_directory(tmp_path, store=SourceStore(tmp_path / "store"))
    assert report["count"] == 1
    assert report["added"][0]["path"].endswith("a.md")
    assert any(row["reason"] == "empty" for row in report["skipped"])
    with pytest.raises(FileNotFoundError):
        import_directory(tmp_path / "missing")


def test_gea_patterns_mark_support_levels():
    entries = [
        {"id": "p1", "success": True}, {"id": "p1", "success": True},
        {"id": "p1", "success": False},
        {"id": "p2", "success": True},
    ]
    patterns = build_patterns(entries, supported_at=3)
    by_id = {pattern.id: pattern for pattern in patterns}
    assert by_id["p1"].state == "supported"
    assert by_id["p2"].state == "provisional"
    assert by_id["p1"].support == pytest.approx(0.6667, abs=1e-3)
    assert [row["id"] for row in recommend(patterns)] == ["p1"]


def test_strategy_proposer_needs_support_and_steps():
    patterns = [
        {"id": "p1", "support": 0.8, "attempts": 5,
         "steps": ["retry with backoff", "log the attempt"]},
        {"id": "p2", "support": 0.8, "attempts": 5, "steps": []},
        {"id": "p3", "support": 0.4, "attempts": 5, "steps": ["x"]},
    ]
    proposals = propose(patterns)
    assert [row.id for row in proposals] == ["strategy-p1"]
    assert proposals[0].steps[0] == "retry with backoff"
    assert propose([]) == []


def test_multi_state_memory_refuses_illegal_transitions():
    memory = MultiStateMemory()
    memory.add(Entry("a", "text"))
    memory.transition("a", "active", reason="validated")
    assert memory.counts()["active"] == 1
    memory.transition("a", "retired", reason="superseded")
    assert memory.counts()["retired"] == 1
    with pytest.raises(ValueError):
        memory.transition("a", "active")
    with pytest.raises(ValueError):
        memory.add(Entry("a", "duplicate"))
    with pytest.raises(KeyError):
        memory.transition("missing", "active")
    assert memory.list(state="retired")[0]["id"] == "a"
    assert len(memory.list(state="retired")[0]["history"]) == 3


def test_claim_audit_lists_what_needs_checking():
    weak = audit("This is proven and always works; 100% of tests pass.")
    kinds = {row["kind"] for row in weak["findings"]}
    assert "absolute-claim" in kinds
    assert "uncited-number" in kinds
    assert "no-artefact" in kinds
    strong = audit("Ran `python3 -m pytest tests -q`: 276 passed; see reports/VERIFICATION_LOG.md.")
    assert strong["ok"] is True
    assert summarise(weak["findings"])["absolute-claim"] >= 1


def test_confidence_card_marks_unknowns():
    card = build_card("run t-1", {"coverage": 0.91,
                                  "latency": {"value": 120, "provenance": "DERIVED"},
                                  "calibration": None})
    assert card["complete"] is False
    assert card["unknown"] == ["calibration"]
    lines = {line["label"]: line for line in card["lines"]}
    assert lines["coverage"]["provenance"] == "MEASURED"
    assert lines["latency"]["provenance"] == "DERIVED"
    assert lines["calibration"]["value"] == "unknown"


def test_cost_guard_stops_on_the_cap():
    guard = CostGuard(cap_usd=1.0)
    assert guard.allows(0.5) is True
    guard.charge(0.4)
    assert guard.status()["state"] == "OK"
    guard.charge(0.5)
    assert guard.status()["state"] == "WARNING"
    assert guard.projected_next() == 1.35
    guard.charge(0.2)
    assert guard.status()["state"] == "BUDGET_STOPPED"
    assert guard.allows(0.1) is False
    with pytest.raises(ValueError):
        CostGuard(cap_usd=0)
    with pytest.raises(ValueError):
        guard.charge(-1)


def test_bandwidth_refuses_a_zero_duration():
    rate = measure(1_000_000, 2.0)
    assert rate.mb_per_second == 0.5
    assert rate.gbps == pytest.approx(0.004)
    with pytest.raises(ValueError):
        measure(1, 0)
    assert effective(1_000_000, 0) is None
    assert effective(1_000_000, 1.0, concurrency=4)["per_stream_mb_per_second"] == 0.25
