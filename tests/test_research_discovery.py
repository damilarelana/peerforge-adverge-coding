"""Queries, routing, admission, patterns, queue, counterfactuals, orchestration."""
from __future__ import annotations

import pytest

from adverge.research_discovery.counterfactual_break import test as break_test
from adverge.research_discovery.discovery_orchestrator import run as run_stages
from adverge.research_discovery.graphify_integrator import integrate
from adverge.research_discovery.pattern_detector import detect
from adverge.research_discovery.persistent import DiscoveryQueue
from adverge.research_discovery.query_generator import generate
from adverge.research_discovery.source_router import route
from adverge.research_discovery.web_admission import admit


def test_query_generation_drops_duplicates():
    report = generate("ship the parser", ["grammar", "grammar", "lexer"], limit=2)
    assert report["queries"] == ["grammar", "lexer"]
    assert generate("goal", [])["queries"] == ["evidence for: goal"]
    with pytest.raises(ValueError):
        generate("", [])


def test_source_routing_prefers_primary_sources():
    sources = [{"id": "b", "url": "u", "tags": ["papers"], "trust": "secondary"},
               {"id": "a", "url": "u", "tags": ["papers"], "trust": "primary"},
               {"id": "c", "url": "u", "tags": ["news"]}]
    report = route("parser", sources, kind="papers")
    assert [row["id"] for row in report["sources"]] == ["a", "b"]
    assert route("x", sources, kind="market")["count"] == 0
    with pytest.raises(ValueError):
        route("", sources)


def test_web_admission_refuses_private_and_empty():
    assert admit("https://example.org/a", "body")["admitted"] is True
    assert admit("ftp://example.org/a", "body")["reason"] == "unsupported scheme"
    assert admit("http://127.0.0.1/a", "body")["reason"] == "private address"
    assert admit("https://example.org/a", "   ")["reason"] == "empty body"
    assert admit("https://example.org/a", "x" * 20, max_bytes=5)["admitted"] is False


def test_pattern_detection_needs_two_sources():
    docs = [{"id": "a", "text": "parser grammar lexer"},
            {"id": "b", "text": "parser grammar"}]
    report = detect(docs)
    terms = {row["term"] for row in report["clusters"]}
    assert "parser" in terms and "grammar" in terms
    assert "lexer" not in terms
    with pytest.raises(ValueError):
        detect(docs, minimum=1)


def test_discovery_queue_persists_and_refuses_illegal_moves(tmp_path):
    queue = DiscoveryQueue(tmp_path / "q.jsonl")
    queue.add("first")
    assert queue.pending()[0]["state"] == "queued"
    queue.move(1, "running")
    assert queue.move(1, "done")["state"] == "done"
    with pytest.raises(ValueError):
        queue.move(1, "running")
    reopened = DiscoveryQueue(tmp_path / "q.jsonl")
    assert reopened.pending() == []


def test_counterfactual_break_is_load_bearing():
    supported = break_test("parser works", ["grammar", "tests"], remove="grammar")
    assert supported["verdict"] == "supported"
    broken = break_test("parser works", ["grammar"], remove="grammar")
    assert broken["break"] is True and broken["verdict"] == "unsupported"
    with pytest.raises(ValueError):
        break_test("x", ["a"], remove="b")


def test_graphify_reports_isolated_nodes():
    report = integrate([{"id": "a", "cites": ["b"]}, {"id": "c"}])
    assert report["nodes"] == 3 and report["edges"] == 1
    assert report["isolated"] == ["c"]


def test_orchestrator_stops_at_first_failure():
    report = run_stages({"query": lambda: "ok",
                         "route": lambda: 1 / 0,
                         "admit": lambda: True})
    assert report["failed"] == ["route"] and report["ok"] is False
    assert [row["stage"] for row in report["stages"]] == ["query", "route"]
    complete = run_stages({"query": lambda: 1, "route": lambda: 2,
                           "admit": lambda: 3, "extract": lambda: 4,
                           "integrate": lambda: 5})
    assert complete["ok"] is True
