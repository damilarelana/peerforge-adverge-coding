"""Pattern schema, seeds, retrieval, composition, memory, growth, federation."""
from __future__ import annotations

import pytest

from adverge.patterns.composition import compose
from adverge.patterns.cross_field import transfer
from adverge.patterns.failure_memory import FailureMemory
from adverge.patterns.federation import federate
from adverge.patterns.fidelity import check
from adverge.patterns.gap_signal import signal
from adverge.patterns.growth_loop import GrowthLoop
from adverge.patterns.retrieval import search
from adverge.patterns.schema import Pattern
from adverge.patterns.seed_loader import load, seeds


def test_pattern_requires_kind_body_and_source():
    with pytest.raises(ValueError):
        Pattern("p1", "strategy", "")
    with pytest.raises(ValueError):
        Pattern("p1", "vibes", "body", ["s"])
    with pytest.raises(ValueError):
        Pattern("p1", "strategy", "body", [])
    good = Pattern("p1", "strategy", "body", ["Part 38"], ["testing"])
    assert good.as_dict()["sources"] == ["Part 38"]


def test_seed_catalogue_loads_without_duplicates():
    report = load(seeds())
    assert report["ok"] is True and report["count"] == 3
    assert load([seeds()[0], seeds()[0]])["duplicates"]


def test_retrieval_ranks_by_tag_overlap():
    catalogue = [pattern.as_dict() for pattern in seeds()]
    report = search("ui layout", catalogue)
    assert report["hits"][0]["pattern"]["id"] == "seed-rail"
    assert search("", catalogue)["count"] == 0
    assert search("unrelated", catalogue)["count"] == 0


def test_composition_flags_exclusive_conflicts():
    a = {"id": "a", "tags": ["layout"]}
    b = {"id": "b", "tags": ["layout"]}
    report = compose([a, b], exclusive_tags=["layout"])
    assert report["ok"] is False and report["conflicts"][0]["tag"] == "layout"
    assert compose([a, {"id": "c", "tags": ["tool"]}],
                   exclusive_tags=["layout"])["ok"] is True


def test_failure_memory_never_invents_a_fix():
    memory = FailureMemory()
    assert memory.lookup("E1")["fix"] is None
    memory.record("E1")
    assert memory.lookup("E1")["known"] is True
    assert memory.lookup("E1")["fix"] == ""
    memory.record("E1", fix="raise timeout", evidence="run 4")
    assert memory.lookup("E1")["fix"] == "raise timeout"
    assert memory.summary()["with_fix"] == 1


def test_fidelity_and_gap_signal():
    assert check({"id": "p", "body": "x"}, required=["body"])["ok"] is True
    assert check({"id": "p"}, required=["body"])["missing"] == ["body"]
    catalogue = [pattern.as_dict() for pattern in seeds()]
    assert signal("layout", catalogue)["gap"] is False
    gap = signal("missing-kind", catalogue, query="q")
    assert gap["gap"] is True and "missing-kind" in gap["message"]


def test_growth_needs_distinct_tasks():
    loop = GrowthLoop(minimum_tasks=2)
    assert loop.observe("sig", "t1")["promote"] is False
    assert loop.observe("sig", "t1")["tasks"] == 1
    assert loop.observe("sig", "t2")["promote"] is True
    assert loop.promoted() == ["sig"]


def test_transfer_requires_the_same_interface():
    pattern = {"id": "p", "requires": ["read", "write"]}
    assert transfer(pattern, target_field="etl", target_fields=["read", "write"])["ok"]
    denied = transfer(pattern, target_field="etl", target_fields=["read"])
    assert denied["ok"] is False and denied["missing"] == ["write"]


def test_federation_reports_conflicts():
    report = federate({"a": [{"id": "p1"}], "b": [{"id": "p1"}, {"id": "p2"}]})
    assert report["count"] == 2
    assert report["conflicts"][0]["id"] == "p1"
    assert report["ok"] is False
