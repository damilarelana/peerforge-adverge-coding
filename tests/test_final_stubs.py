"""Final 30 stubs: memory, provenance, pipelines, review, service, sandbox."""
from __future__ import annotations

import pytest

from adverge.memory.jev_compaction import compact
from adverge.meta_learning.registry import Registry as MetaRegistry
from adverge.ml.provenance import Provenance
from adverge.parallelism.multi_buffer import MultiBuffer
from adverge.perf.limits import check as limit_check
from adverge.persistence.run_provenance import RunProvenance
from adverge.physics.trapped_photon_harness import simulate
from adverge.pipeline import run as run_pipeline
from adverge.prefetch.workspace_prefetcher import plan as prefetch_plan
from adverge.prewarming.agent_pool import WarmPool
from adverge.profiling.realtime import Realtime
from adverge.prompts.registry import PromptRegistry
from adverge.proof.mandatory_gate import check as proof_check
from adverge.quality.paper_grounding import audit as paper_audit
from adverge.query.repository_query import find
from adverge.queue.bounded_queue import BoundedQueue
from adverge.receipts.writer import ReceiptWriter
from adverge.recovery.resume import plan as resume_plan
from adverge.reroute.actions import choose
from adverge.resources.providers import select
from adverge.retrieval.semantic_find import find as semantic_find
from adverge.review.review_queue import ReviewQueue
from adverge.sentinel.pruned_pool import PrunedPool
from adverge.sentinel.rsi_feedback import classify
from adverge.service.routes import check as route_check
from adverge.skilleval.tier3_live import gate
from adverge.task.sandbox import Sandbox
from adverge.ui.review_queue import rows as ui_rows
from adverge.visualization import build as chart_build


def test_memory_and_ml_records():
    report = compact([{"id": "a", "value": 2}, {"id": "b", "value": 1}], budget=1)
    assert report["kept"][0]["id"] == "a" and report["dropped"] == 1
    registry = MetaRegistry()
    registry.add("r1", "rule", scope="code")
    assert registry.for_scope("code")[0]["name"] == "r1"
    with pytest.raises(ValueError):
        registry.add("r1", "again")
    assert Provenance("m", "1", "h").as_dict()["version"] == "1"
    with pytest.raises(ValueError):
        RunProvenance("", "h", 1)


def test_buffers_limits_photon_pipeline_prefetch_pool():
    buffers = MultiBuffer(size=2)
    assert buffers.write("x")["ok"] is True
    assert buffers.write("y")["ok"] is False
    assert buffers.drain() == ["x"]
    assert limit_check(5, limit=10)["allowed"] is True
    assert limit_check(15, limit=10)["remaining"] == -5
    assert simulate(bounces=3, reflectivity=0.5)["energy"] == 0.125
    assert simulate(bounces=2, reflectivity=0.0)["escaped"] is True
    pipeline = run_pipeline([lambda v: v + 1, lambda v: v * 2], 1)
    assert pipeline["value"] == 4 and pipeline["ok"] is True
    broken = run_pipeline([lambda v: 1 / 0], 1)
    assert broken["ok"] is False
    assert prefetch_plan(["a", "b", "a"])["prefetch"] == ["b"]  # the current file is not prefetched again
    pool = WarmPool(target=1)
    assert pool.warm("x")["complete"] is True
    assert pool.warm("y")["ok"] is False


def test_profiling_prompts_and_proof():
    realtime = Realtime()
    realtime.start("stage")
    assert realtime.stop("stage")["ok"] is True
    assert realtime.stop("stage")["ok"] is False
    prompts = PromptRegistry()
    prompts.add("p", "text")
    assert prompts.get("p")["version"] == 1
    with pytest.raises(KeyError):
        prompts.get("missing")
    assert proof_check([])["verdict"] == "cannot_determine"
    assert proof_check([{"discharged": True}])["verdict"] == "proved"
    assert proof_check([{"discharged": False}])["verdict"] == "open"


def test_quality_query_queue_and_receipts(tmp_path):
    assert paper_audit([{"id": "c", "source": "s", "locator": "p1"}])["ok"] is True
    (tmp_path / "a.py").write_text("needle")
    assert find(tmp_path, contains="needle")["matches"] == ["a.py"]
    queue = BoundedQueue(1)
    assert queue.push("a")["ok"] is True
    assert queue.push("b")["ok"] is False
    assert queue.pop() == "a"
    writer = ReceiptWriter(tmp_path / "r.jsonl")
    assert writer.write("k", digest="d", body={})["ok"] is True
    assert writer.write("k", digest="d", body={})["replay"] is True
    assert writer.write("k", digest="x", body={})["ok"] is False


def test_recovery_reroute_resources_retrieval():
    assert resume_plan({"stage": "test"}, stages=["build", "test"])["ok"] is True
    assert resume_plan({"stage": "ghost"}, stages=["test"])["ok"] is False
    assert choose("timeout")["action"] == "retry"
    assert choose("weird")["action"] == "escalate"
    providers = [{"id": "a", "capacity": 5}, {"id": "b", "capacity": 1}]
    assert select(providers, need=2)["chosen"] == "a"
    assert select([], need=1)["chosen"] is None
    hits = semantic_find("parser tokens", [{"id": "1", "text": "parser reads tokens"}])
    assert hits["hits"][0]["chunk"]["id"] == "1"
    assert semantic_find("", [])["count"] == 0


def test_review_service_sandbox_ui_chart(tmp_path):
    queue = ReviewQueue()
    queue.add("r1", reason="check")
    assert queue.decide("r1", accept=True, reason="ok")["state"] == "accepted"
    with pytest.raises(KeyError):
        queue.decide("r1", accept=False, reason="again")
    routes = [("GET", "/api/v3/run/{id}"), ("POST", "/api/v3/run")]
    assert route_check("GET", "/api/v3/run/42", routes=routes)["matched"] is True
    assert route_check("PUT", "/api/v3/nope", routes=routes)["status"] == 404
    assert gate(enabled=False, live=True)["state"] == "skipped"
    assert gate(enabled=True, live=True)["run"] is True
    sandbox = Sandbox(tmp_path)
    assert sandbox.write("a.txt", "x")["ok"] is True
    assert sandbox.resolve("../escape")["ok"] is False
    rendered = ui_rows([{"id": "1", "reason": "r"}, {"reason": ""}])
    assert rendered["count"] == 1 and rendered["dropped"]
    chart = chart_build(__import__("adverge.subsystems.lieflat_charts",
                                   fromlist=["Series"]).Series("s", [1, 2]))
    assert chart["max"] == 2
    pool = PrunedPool(capacity=1)
    assert pool.add({"id": "a", "score": 1})["kept"] == 1
    assert pool.add({"id": "b", "score": 2})["pruned"] == 1
    assert classify(0.001)["label"] == "flat"
