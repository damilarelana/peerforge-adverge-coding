"""AgentsView, repo query, diagram, audit, and pushback contracts."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from adverge.agentsview.batch_writer import BatchWriter
from adverge.agentsview.client import ConversationClient
from adverge.analysis.diagram_verifier import verify, verify_all
from adverge.api.facade import Facade
from adverge.api.repo_query import RepoQuery
from adverge.audit.ablation_auditor import AblationError, audit, bootstrap_ci, paired_diff
from adverge.audit.comparison import FIXTURE_VALUES, MissingEvidence, compare
from adverge.autonomy.pushback import classify, escalate
from adverge.security.host_enforcement import ContainmentError


def test_agentsview_client_is_read_only_and_bounded():
    calls = []

    def query(sql, params):
        calls.append((sql, list(params)))
        if params and params[0] == "missing":
            return []
        return [{"id": "c1", "title": "t", "agent": "opencode", "updated_at": "x",
                 "messages": 3}]

    client = ConversationClient(query)
    rows = client.conversations(limit=1000)
    assert rows[0]["id"] == "c1"
    assert calls[0][1][0] == 200  # clamped
    client.conversations(agent="opencode")
    assert "WHERE agent" in calls[1][0]
    assert client.conversation("c1")["messages"] == 3
    assert client.search("title")[0]["id"] == "c1"
    with pytest.raises(ValueError):
        client.search(" ")
    assert client.conversation("missing") is None


def test_batch_writer_dedupes_and_keeps_failed_batch():
    batches = []
    writer = BatchWriter(batches.append, max_batch=2)
    assert writer.add({"id": "a"}) is True
    assert writer.add({"id": "a"}) is False
    assert writer.add({"id": "b"}) is True
    assert len(batches) == 1 and len(batches[0]) == 2
    assert writer.stats()["duplicates"] == 1

    def broken(batch):
        raise RuntimeError("sink down")

    failing = BatchWriter(broken, max_batch=10)
    failing.add({"id": "x"})
    with pytest.raises(RuntimeError):
        failing.flush()
    assert failing.pending() == 1
    assert failing.stats()["failed_flushes"] == 1


def test_diagram_verifier_checks_structure(tmp_path):
    good_html = tmp_path / "good.html"
    good_html.write_text('<html><body><svg><text fill="#4DD0E1">label</text>'
                         '</svg></body></html>')
    assert verify(good_html)["ok"] is True
    external = tmp_path / "ext.html"
    external.write_text('<html><img src="https://x/y.png"><text>a</text></html>')
    assert "external reference" in " ".join(verify(external)["errors"])
    no_palette = tmp_path / "p.html"
    no_palette.write_text("<html><text>label</text></html>")
    assert any("palette" in error for error in verify(no_palette)["errors"])
    data = tmp_path / "d.json"
    data.write_text(json.dumps({"nodes": [{"id": "a"}, {"id": "a"}],
                                "edges": [{"from": "a", "to": "b"}]}))
    errors = " ".join(verify(data)["errors"])
    assert "duplicate" in errors and "unknown node" in errors
    mmd = tmp_path / "m.mmd"
    mmd.write_text("flowchart LR\n A[a --> B[b\n")
    assert any("unbalanced" in error for error in verify(mmd)["errors"])
    summary = verify_all(tmp_path)
    assert summary["checked"] >= 4 and summary["failed"] >= 3


def test_repo_query_contains_and_bounds(tmp_path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "mod.py").write_text(
        "def target() -> int:\n    return 1\n\nVALUE = 'needle'\n")
    (tmp_path / "bin.dat").write_bytes(b"\x00\x01")
    query = RepoQuery(tmp_path)
    assert "pkg/mod.py" in query.list_files(suffix=".py")
    assert query.find_symbol("target")[0]["line"] == 1
    assert query.grep("needle")[0]["path"] == "pkg/mod.py"
    assert query.read("bin.dat")["outcome"] == "UNREADABLE"
    assert query.read("missing.py")["outcome"] == "UNREADABLE"
    with pytest.raises(ContainmentError):
        query.read(Path(tmp_path).parent / "outside.py")
    with pytest.raises(ValueError):
        query.find_symbol("")
    assert query.tree(limit=5)["count"] >= 1


def test_facade_is_read_only(tmp_path):
    task_dir = tmp_path / "tasks" / "t1"
    task_dir.mkdir(parents=True)
    (task_dir / "cost.json").write_text('{"cost_usd": 0.5}')
    (task_dir / "task.md").write_text("task")
    facade = Facade(tmp_path, tasks_dir=tmp_path / "tasks",
                    ledger_root=tmp_path / "ledger")
    info = facade.info()
    assert info["task_count"] == 1 and info["version"] == "9.10"
    task = facade.task("t1")
    assert task["observed"] is True and task["cost"]["cost_usd"] == 0.5
    assert facade.task("nope")["observed"] is False
    assert "ledger" in facade.summary()


def test_ablation_auditor_refuses_and_detects():
    with pytest.raises(AblationError):
        paired_diff([1.0], [1.0, 2.0])
    with pytest.raises(AblationError):
        bootstrap_ci([])
    with pytest.raises(AblationError):
        audit([1, 2], [1, 2], min_samples=5)
    baseline = [0.5] * 10
    candidate = [0.9] * 10
    report = audit(baseline, candidate, samples=200)
    assert report["significant"] is True and report["direction"] == "improved"
    assert report["ci"][0] > 0
    worse = audit(candidate, baseline, samples=200)
    assert worse["direction"] == "regressed" and worse["ok"] is False


def test_comparison_refuses_fixtures_and_missing_data():
    with pytest.raises(MissingEvidence):
        compare({})
    with pytest.raises(MissingEvidence):
        compare({"baseline": list(FIXTURE_VALUES),
                 "candidate": [0.9] * 5})
    with pytest.raises(MissingEvidence):
        compare({"baseline": ["x"] * 5, "candidate": [1] * 5})
    report = compare({"baseline": [0.1] * 6, "candidate": [0.2] * 6,
                      "source": "unit"}, samples=200)
    assert report["source"] == "unit" and report["mean_diff"] > 0


def test_pushback_levels_and_escalation():
    hard = classify("this is proven correct and always works")
    assert hard["level"] == "hard" and hard["questions"]
    supported = classify("this is proven", evidence="test exit 0 and measured coverage",
                         confidence=0.9)
    assert supported["level"] == "none" and supported["questions"] == []
    soft = classify("the parser handles this", confidence=0.4)
    assert soft["level"] == "soft"
    assert escalate("none", "hard") == "hard"
    assert escalate("hard", "soft") == "hard"
    with pytest.raises(ValueError):
        classify("")
    with pytest.raises(ValueError):
        escalate("none", "loud")