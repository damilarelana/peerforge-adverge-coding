"""Knowledge routing, memory, release gate, import, sources, and wiki."""
from __future__ import annotations

import pytest

from adverge.knowledge.episodic_memory import Episode, EpisodicMemory
from adverge.knowledge.gea_index import GEAIndex
from adverge.knowledge.migrations.import_to_sqlite import import_jsonl, rows
from adverge.knowledge.release_gate import discover, run_release_gate, summary
from adverge.knowledge.source_api import SourceAPI
from adverge.knowledge.voi_router import Candidate, choose, should_ask, value_of
from adverge.knowledge.wiki import Page, index, render
from adverge.knowledge.wiki_maintainer import build_page, collect, maintain


def test_voi_prefers_cheap_informative_questions():
    best = Candidate("cheap", 0.9, 0.9, 0.1)
    expensive = Candidate("costly", 0.9, 0.9, 10.0)
    pointless = Candidate("noise", 0.9, 0.9, 0.1, can_change_decision=False)
    report = choose([expensive, pointless, best], max_cost=1.0)
    assert report["chosen"] == "cheap"
    assert report["skipped"] == ["noise"]
    assert value_of(pointless) == 0.0
    assert value_of(best) > value_of(expensive)
    assert should_ask({"id": "q", "uncertainty": 0.9, "expected_reduction": 0.9,
                      "cost": 1.0}) is True
    assert choose([], max_cost=1.0)["chosen"] is None
    with pytest.raises(ValueError):
        Candidate("bad", 1.5, 0.5, 1.0)


def test_episodic_recall_blends_relevance_and_recency():
    memory = EpisodicMemory(max_episodes=3)
    import time
    now = time.time()
    memory.add(Episode("e1", "t1", "parser failed on json", "failed",
                       ts="2026-11-01T00:00:00Z"))
    memory.add(Episode("e2", "t2", "parser passed on json", "completed",
                       ts="2026-11-02T00:00:00Z"))
    memory.add(Episode("e3", "t3", "unrelated kitchen", "completed",
                       ts="2026-11-02T00:00:00Z"))
    hits = memory.recall("json parser", limit=2, now=now)
    assert len(hits) == 2
    assert {hit["id"] for hit in hits} <= {"e1", "e2"}
    assert hits[0]["score"] >= hits[1]["score"]
    assert memory.outcomes() == {"completed": 2, "failed": 1}
    memory.add(Episode("e4", "t4", "fourth", "completed"))
    assert len(memory) == 3
    with pytest.raises(ValueError):
        memory.add(Episode("e4", "t4", "duplicate"))


def test_gea_index_ranks_by_matching_terms():
    index_ = GEAIndex()
    index_.add({"id": "1", "title": "retry with backoff", "text": "exponential"})
    index_.add({"id": "2", "title": "retry only", "text": "nothing else"})
    hits = index_.search("retry backoff")
    assert hits[0]["id"] == "1" and hits[0]["hits"] == 2
    assert index_.search("") == []
    assert index_.stats()["entries"] == 2


def test_release_gate_refuses_to_pass_without_evidence(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    assert run_release_gate(empty)["verdict"] == "cannot_determine"
    case_dir = tmp_path / "cases"
    case_dir.mkdir()
    (case_dir / "a.md").write_text("case a")
    (case_dir / "b.md").write_text("case b")
    assert run_release_gate(case_dir)["verdict"] == "cannot_determine"
    passing = run_release_gate(case_dir, runner=lambda path: {"passed": True})
    assert passing["verdict"] == "pass"
    assert summary(passing).startswith("PASS: 2/2")
    failing = run_release_gate(case_dir, runner=lambda path: {
        "passed": path.name == "a.md"})
    assert failing["verdict"] == "fail" and failing["details"]["failed"] == 1
    crashing = run_release_gate(case_dir, runner=lambda path: 1 / 0)
    assert crashing["verdict"] == "fail"
    assert discover(case_dir)
    with pytest.raises(FileNotFoundError):
        discover(tmp_path / "missing")


def test_jsonl_import_is_idempotent_and_counts_malformed(tmp_path):
    source = tmp_path / "events.jsonl"
    source.write_text('{"id": "a", "v": 1}\n'
                      '{"id": "b", "v": 2}\n'
                      'not json\n'
                      '{"v": 3}\n', encoding="utf-8")
    first = import_jsonl(source, tmp_path / "db.sqlite")
    assert first["parsed"] == 2 and first["malformed"] == 2
    assert first["stored"] == 2
    second = import_jsonl(source, tmp_path / "db.sqlite")
    assert second["stored"] == 2, "re-import must not duplicate rows"
    stored = rows(tmp_path / "db.sqlite")
    assert [row["id"] for row in stored] == ["a", "b"]
    with pytest.raises(ValueError):
        import_jsonl(source, tmp_path / "db.sqlite", table="bad name")


def test_source_api_wraps_the_store_rules(tmp_path):
    api = SourceAPI(tmp_path / "sources")
    added = api.add(url="https://example.org/a", title="A", text="hello")
    assert api.list()["count"] == 1
    assert api.get(added["id"])["title"] == "A"
    assert api.text(added["id"]) == "hello"
    assert api.summary()["total"] == 1
    api.tombstone(added["id"], "superseded")
    assert api.list(status="tombstone")["count"] == 1
    with pytest.raises(KeyError):
        api.get("missing")
    with pytest.raises(Exception):
        api.add(url="ftp://example.org/x")


def test_wiki_pages_mark_uncited_content():
    cited = Page("parser", "Parser", "How the parser works.",
                 citations=["trace:1"])
    assert cited.cited is True
    assert "## Sources" in render(cited)
    uncited = Page("notes", "Notes", "No sources here.")
    assert uncited.cited is False
    assert "uncited" in render(uncited)
    report = index([cited, uncited])
    assert report["uncited"] == ["notes"]
    with pytest.raises(ValueError):
        Page("bad slug!", "Title", "Body")


def test_wiki_maintainer_requires_repeated_evidence():
    traces = [
        {"id": "t1", "signature": "E_TIMEOUT", "kind": "failure"},
        {"id": "t2", "signature": "E_TIMEOUT", "kind": "failure",
         "fix": "raise the timeout"},
        {"id": "t3", "signature": "E_ONCE", "kind": "failure"},
    ]
    facts = collect(traces, min_evidence=2)
    assert [fact["signature"] for fact in facts] == ["E_TIMEOUT"]
    page = build_page("E_TIMEOUT", trace_ids=["t1", "t2"], fix="raise the timeout")
    assert page.citations == ["trace:t1", "trace:t2"]
    assert "raise the timeout" in page.body
    report = maintain(traces)
    assert report["written"] == 1
    with pytest.raises(ValueError):
        build_page("E_TIMEOUT", trace_ids=[])
