"""Knowledge retrieval and benchmark contracts (Parts 35, 37, 244, 347)."""
from __future__ import annotations

import json

import pytest

from adverge.benchmark.adaptive_pool import AdaptivePool
from adverge.benchmark.runner import Case, cases_from_rows, run_case, run_suite
from adverge.benchmark.sweep import SweepError, expand, run_sweep, top_k
from adverge.decisions.primitives import DecisionKind
from adverge.knowledge.goal_gate import GoalGate, evaluate_goal
from adverge.knowledge.reranker import bm25, rerank, tokenize
from adverge.knowledge.source_digest import assemble, verify, write
from adverge.knowledge.source_extract import chunk, extract, normalise, pattern_candidates, sniff
from adverge.knowledge.source_fetch import (FetchDisabled, FetchError, fetch,
                                            validate_url)
from adverge.knowledge.source_store import SourceError, SourceStore
from adverge.knowledge.sufficiency_gate import coverage, gate


# -------------------------------------------------------------------- reranker
def test_tokenize_and_bm25_order():
    documents = [tokenize("alpha beta gamma"), tokenize("delta epsilon"),
                 tokenize("alpha alpha beta")]
    scores = bm25(documents, tokenize("alpha beta"))
    assert scores[2] > scores[1]
    ranked = rerank("alpha beta", [
        {"id": "a", "text": "alpha beta gamma"},
        {"id": "b", "text": "delta epsilon"},
        {"id": "c", "text": "alpha alpha beta"}], top_k=2)
    assert ranked[0]["id"] == "c"
    assert len(ranked) == 2


def test_sufficiency_gate_abstains_without_passages():
    verdict = gate("how do I parse json", [])
    assert verdict.kind is DecisionKind.ABSTAIN
    enough = gate("parse json", [{"text": "parse json with the json module"}])
    assert enough.kind is DecisionKind.ALLOW
    weak = gate("parse json xml yaml toml", [{"text": "parse json"}])
    assert weak.kind is DecisionKind.DENY
    report = coverage("parse json", [{"text": "parse json"}])
    assert report["coverage"] == 1.0 and report["missing"] == []


# ---------------------------------------------------------------- source store
def test_source_store_lifecycle(tmp_path):
    store = SourceStore(tmp_path / "sources")
    row = store.add(url="https://example.org/a", title="A", text="hello world",
                    tags=["b", "a"])
    assert row["tags"] == ["a", "b"]
    assert store.get(row["id"])["url"] == "https://example.org/a"
    assert store.text(row["id"]) == "hello world"
    with pytest.raises(SourceError):
        store.add(url="https://example.org/a")
    tomb = store.tombstone(row["id"], "superseded")
    assert tomb["status"] == "tombstone"
    assert store.list(status="tombstone")[0]["tombstone_reason"] == "superseded"
    with pytest.raises(SourceError):
        store.tombstone("nope", "reason")
    with pytest.raises(SourceError):
        store.add(url="https://example.org/b", status="invented")


def test_source_fetch_refuses_private_and_needs_transport():
    with pytest.raises(FetchError):
        validate_url("ftp://example.org/x")
    with pytest.raises(FetchError):
        validate_url("http://127.0.0.1/x")
    with pytest.raises(FetchError):
        validate_url("http://example.org:8080/x")
    assert validate_url("https://example.org/x")["host"] == "example.org"
    with pytest.raises(FetchError):
        validate_url("https://other.example/x", allow_hosts=["example.org"])
    with pytest.raises(FetchDisabled):
        fetch("https://example.org/x")
    result = fetch("https://example.org/x",
                   fetch_impl=lambda url, timeout: b"<html>hi</html>",
                   allow_hosts=["example.org"])
    assert result["content"].startswith(b"<html>")


# -------------------------------------------------------------------- extract
def test_extract_sniff_normalise_chunk_patterns():
    assert sniff(b'{"a": 1}') == "json"
    assert sniff(b"<html><body>x</body></html>") == "html"
    assert normalise("<p>Hello&nbsp;<b>world</b></p>") == "Hello world"
    chunks = chunk("word " * 400, size=200, overlap=20)
    assert len(chunks) > 1
    assert chunks[0]["index"] == 0
    patterns = pattern_candidates([
        {"index": 0, "text": "# Title\n\ndef parse(text):\n    return text\n"}])
    kinds = {row["kind"] for row in patterns}
    assert kinds == {"heading", "definition"}
    with pytest.raises(ValueError):
        chunk("x", size=10, overlap=10)


def test_e212_pdf_is_attachment_only_with_no_extractor():
    result = extract(b"%PDF-1.7\n...binary...")
    assert result["attachment_only"] is True
    assert result["extractor"] == "none"
    assert result["text"] == "" and result["chunks"] == []
    assert result["reason"] == "pdf_no_extractor"


def test_e214_js_only_shell_is_named_not_empty_content():
    result = extract(b'<html><body><div id="root"></div>'
                     b'<script>render()</script></body></html>')
    assert result["text"] == ""
    assert result["reason"] == "js_shell"
    assert result["empty"] is True


def test_source_digest_assembles_and_verifies(tmp_path):
    source = {"id": "src1", "url": "https://example.org/a", "sha256": "abc"}
    extraction = {"kind": "markdown", "text": "# T\n", "chunks": [
        {"index": 0, "text": "# T\nbody"}], "patterns": [
        {"kind": "heading", "name": "T"}]}
    digest = assemble(source, extraction)
    assert digest["trace"]["chunks_used"] == 1
    assert digest["trace"]["digest_sha256"]
    path = write(digest, tmp_path / "digests")
    assert path.read_text().startswith("## Source src1")
    assert verify(digest, extraction)["ok"] is True
    broken = json.loads(json.dumps(digest))
    broken["trace"]["digest_sha256"] = "0" * 64
    assert verify(broken, extraction)["ok"] is False


# ------------------------------------------------------------------ goal gate
def test_goal_gate_outcomes():
    abstain = GoalGate(goal="ship").evaluate()
    assert abstain["verdict"]["kind"] == "ABSTAIN"
    passing = GoalGate(goal="ship", runner=lambda goal: True).evaluate()
    assert passing["verdict"]["kind"] == "ALLOW"
    failing = GoalGate(goal="ship", runner=lambda goal: False, max_attempts=2).evaluate()
    assert failing["verdict"]["kind"] == "DENY" and failing["attempts"] == 2
    broken = GoalGate(goal="ship",
                      runner=lambda goal: (_ for _ in ()).throw(RuntimeError("x"))).evaluate()
    assert broken["verdict"]["kind"] == "DENY"
    assert evaluate_goal("g", lambda: True).kind is DecisionKind.ALLOW
    assert evaluate_goal("g", lambda: False).kind is DecisionKind.DENY


# ------------------------------------------------------------------ benchmark
def test_benchmark_runner_scores_cases():
    cases = [Case("good", "task", min_coverage=0.8),
             Case("bad", "task", expect_status="failed")]

    def invoke(case):
        if case.name == "good":
            return {"status": "completed", "coverage_line": 0.9}
        return {"status": "completed", "coverage_line": 0.9}

    report = run_suite(cases, invoke, min_pass_rate=0.5)
    assert report["ok"] is True and report["passed"] == 1
    failure = run_case(Case("boom", "task"), lambda case: 1 / 0)
    assert failure["passed"] is False and "ZeroDivision" in failure["error"]
    assert len(cases_from_rows([{"name": "n", "task": "t"}])) == 1


def test_sweep_is_bounded_and_ordered():
    combos = expand({"b": [2, 1], "a": ["x"]})
    assert combos == [{"a": "x", "b": 2}, {"a": "x", "b": 1}]
    report = run_sweep({"lr": [0.1, 0.2]}, lambda params: params["lr"])
    assert report["best"]["params"]["lr"] == 0.2
    assert top_k(report, 1)[0]["score"] == 0.2
    with pytest.raises(SweepError):
        run_sweep({"a": [1, 2, 3]}, lambda params: 1.0, max_runs=2)
    with pytest.raises(SweepError):
        expand({"a": []})


def test_adaptive_pool_prefers_success_and_explores():
    pool = AdaptivePool(["a", "b"])
    assert pool.choose() == "a"
    for _ in range(4):
        pool.record("b", True)
    for _ in range(4):
        pool.record("a", False, error="stalled")
    assert pool.choose() == "b"
    assert pool.best() == "b"
    ranked = pool.ranked()
    assert ranked[0]["key"] == "b"
    assert pool.record("new", True).successes == 1
    assert AdaptivePool().choose() is None