"""Evidence-backed truthfulness/security slice.

Covers membership schema/state location, real bounded property-canary
evaluation, the proof workdir seam, and the review inbox produce -> decide ->
apply/boundary contract.  All files live under tmp_path; no network, no real
prover, no production task tree.
"""
from __future__ import annotations

import json
import os
import stat
import time
from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from gui.backend import main as service  # noqa: E402

KEY = {"Authorization": "Bearer test-key"}


@pytest.fixture()
def client(monkeypatch, tmp_path):
    tasks = tmp_path / "tasks"
    tasks.mkdir()
    monkeypatch.setenv("ADVERGE_API_KEY", "test-key")
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setenv("ADVERGE_SOURCES_DIR", str(tmp_path / "sources"))
    monkeypatch.setattr(service, "TASKS_DIR", tasks)
    service.IDEMPOTENCY.clear()
    with TestClient(service.app) as test_client:
        yield test_client


# --------------------------------------------------------------- membership
def _membership_task(tasks: Path, ident: str = "t1"):
    root = tasks / ident
    root.mkdir(parents=True)
    (root / "membership.json").write_text(json.dumps({"members": [{
        "agent_id": "pi", "harness": "pi", "provider_id": "route-a",
        "model_id": "m1", "liveness": "alive", "quality": "pass"}]}),
        encoding="utf-8")
    return root


def test_membership_is_an_object_and_withdrawals_live_in_state_dir(client, tmp_path):
    tasks = tmp_path / "tasks"
    _membership_task(tasks)
    monkeypatch = pytest.MonkeyPatch()
    try:
        monkeypatch.setattr(service, "TASKS_DIR", tasks)
        payload = client.get("/api/v3/membership/t1").json()
        assert isinstance(payload, dict)
        assert payload["observed"] is True
        assert payload["members"][0]["agent_id"] == "pi"
        assert payload["members"][0]["state"] == "active"
        assert payload["members"][0]["provider_id"] == "route-a"
        assert "deepseek" not in json.dumps(payload).lower()

        first = client.post("/api/v3/membership/t1/pi/withdraw",
                            json={"reason": "stalled"}, headers=KEY)
        assert first.status_code == 200 and first.json()["duplicate"] is False
        again = client.post("/api/v3/membership/t1/pi/withdraw",
                            json={"reason": "stalled again"}, headers=KEY)
        assert again.status_code == 200 and again.json()["duplicate"] is True
        path = tmp_path / "state" / "withdrawals.json"
        assert path.is_file()
        rows = json.loads(path.read_text(encoding="utf-8"))["withdrawals"]
        assert len(rows) == 1, "duplicate withdrawal must not append"
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        assert not (Path(service.REPO_ROOT) / "adverge" / "membership"
                    / "withdrawals.json").exists()
        after = client.get("/api/v3/membership/t1").json()
        assert after["members"][0]["state"] == "withdrawn"
        assert after["withdrawals"][0]["reason"] == "stalled"
    finally:
        monkeypatch.undo()


def test_membership_fallback_has_no_vendor_literal_and_corrupt_store_is_named(client, tmp_path):
    tasks = tmp_path / "tasks"
    root = tasks / "t2"
    root.mkdir(parents=True)
    (root / "session_config.json").write_text(json.dumps({"agents": ["pi"]}),
                                              encoding="utf-8")
    monkeypatch = pytest.MonkeyPatch()
    try:
        monkeypatch.setattr(service, "TASKS_DIR", tasks)
        payload = client.get("/api/v3/membership/t2").json()
        assert payload["observed"] is False
        assert payload["members"][0]["state"] == "configured"
        assert payload["members"][0]["provider_id"] != "deepseek"
        assert payload["members"][0]["axis"] == "unobserved"

        state = tmp_path / "state"
        state.mkdir(exist_ok=True)
        (state / "withdrawals.json").write_text("{broken", encoding="utf-8")
        corrupt = client.get("/api/v3/membership/t2").json()
        assert corrupt["readable"] is False
        assert "corrupt" in corrupt["withdrawals_error"]
        refused = client.post("/api/v3/membership/t2/pi/withdraw",
                              json={"reason": "stalled"}, headers=KEY)
        assert refused.status_code == 409
    finally:
        monkeypatch.undo()


def test_membership_decision_persists_and_terminal_run_refuses(client, tmp_path, monkeypatch):
    tasks = tmp_path / "tasks"
    tasks.mkdir(exist_ok=True)
    _membership_task(tasks)
    monkeypatch.setattr(service, "TASKS_DIR", tasks)
    response = client.post("/api/v3/membership/t1/decision",
                           json={"action": "pause", "actor": "ada", "reason": "hold"},
                           headers=KEY)
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True and body["recorded"] is True
    assert body["applied"] is False and body["actor"] == "ada"
    path = tasks / "t1" / "membership_decision.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["action"] == "pause" and saved["version"] == 1
    assert saved["reason"] == "hold" and saved["actor"] == "ada"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    payload = client.get("/api/v3/membership/t1").json()
    assert payload["decision"]["action"] == "pause"
    assert payload["members"][0]["state"] == "paused"

    class Done:
        def get_task_state(self, task_id):
            return {"task_id": task_id, "status": "completed"}

    monkeypatch.setattr(service, "_queue", lambda: Done())
    refused = client.post("/api/v3/membership/t1/decision",
                          json={"action": "continue"}, headers=KEY)
    assert refused.status_code == 409
    unknown = client.post("/api/v3/membership/nope/decision",
                          json={"action": "continue"}, headers=KEY)
    assert unknown.status_code == 404


# ---------------------------------------------------------- property canary
def test_property_canary_evaluates_declared_callables_and_fails_bad_ones(tmp_path):
    from adverge.phases.verify import _property_canary, _property_canary_report

    good = tmp_path / "good"
    (good / "src").mkdir(parents=True)
    (good / "src" / "main.py").write_text(
        "def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")
    passed = _property_canary_report(good, {"property_canary": {"seed": 7, "max_examples": 5}},
                              ["src/main.py"])
    assert passed["status"] == "passed"
    assert passed["callables"] == ["add"]
    assert passed["examples"] == 5
    assert passed["seed"] == 7

    bad = tmp_path / "bad"
    (bad / "src").mkdir(parents=True)
    (bad / "src" / "main.py").write_text(
        "def boom(a: int) -> int:\n    return 1 // 0\n", encoding="utf-8")
    failed = _property_canary_report(bad, {"property_canary": {"max_examples": 3}},
                              ["src/main.py"])
    assert failed["status"] == "failed"
    assert failed["failures"] and "ZeroDivisionError" in failed["failures"][0]["reason"]

    empty = tmp_path / "empty"
    (empty / "src").mkdir(parents=True)
    (empty / "src" / "main.py").write_text("VALUE = 1\n", encoding="utf-8")
    skipped = _property_canary_report(empty, {}, ["src/main.py"])
    assert skipped["status"] == "skipped"
    assert skipped["reason"] == "no_declared_callables"
    assert _property_canary(empty, {}, ["src/main.py"]) is False


# --------------------------------------------------------------- proof seam
def test_proof_runs_in_workspace_and_passes_supplied_facts(tmp_path, monkeypatch):
    from adverge.phases import verify as verify_module
    from adverge.proof import proof_adapter as adapter

    task_dir = tmp_path / "task"
    task_dir.mkdir()
    (task_dir / "claim.txt").write_text("theorem x : True\n", encoding="utf-8")
    ws = tmp_path / "workspace"
    ws.mkdir()
    (ws / "Proof.lean").write_text("theorem x : True := trivial\n", encoding="utf-8")
    captured = {}

    def fake_prove(claim, config, **kwargs):
        captured.update(kwargs)
        captured["claim"] = claim
        return {"state": "proved", "verified": True, "all_passed": True,
                "statement_checked": True, "statement_matches": True,
                "receipt": {"present": True}, "reasons": []}

    monkeypatch.setattr(adapter, "prove", fake_prove)
    config = {"formal_proof": {
        "enabled": True, "timeout_seconds": 12, "generation_mode": "swarm_convergence",
        "generation_budget": 0.5, "artifacts": ["Proof.lean"],
        "main_theorem": "x", "expected_statement": "True",
        "receipt_file": "receipt.txt"}}
    detail = {}
    ok, required = verify_module._proof(ws, config, task_dir, detail=detail)
    assert (ok, required) == (True, True)
    assert captured["workdir"] == ws
    assert captured["timeout"] == 12
    assert captured["artifacts"] == ["Proof.lean"]
    assert captured["theorem"] == "x"
    assert captured["expected_statement"] == "True"
    assert captured["receipt_file"] == "receipt.txt"
    assert not (Path(service.REPO_ROOT) / "claim_proof.txt").exists()
    assert detail["workdir"] == str(ws)
    assert detail["timeout_seconds"] == 12 and detail["duration_ms"] >= 0
    assert detail["generation"]["mode"] == "swarm_convergence"
    assert detail["generation"]["budget_usd"] == 0.5


def test_proof_missing_prover_is_refused_and_not_required_without_claim(tmp_path):
    from adverge.phases import verify as verify_module

    task_dir = tmp_path / "task"
    task_dir.mkdir()
    config = {"formal_proof": {"enabled": True, "provers": ["definitely-no-prover"],
                              "timeout_seconds": 2}}
    assert verify_module._proof(tmp_path, config, task_dir) == (True, False)
    (task_dir / "claim.txt").write_text("theorem x : True\n", encoding="utf-8")
    detail = {}
    ok, required = verify_module._proof(tmp_path, config, task_dir, detail=detail)
    assert (ok, required) == (False, True)
    assert detail["state"] == "spawn_error"
    assert detail["duration_ms"] >= 0


# ------------------------------------------------------------ review inbox
def test_swarm_reviewer_produces_bounded_review_item(tmp_path, monkeypatch):
    from adverge.modes import swarm_reviewer
    from adverge.review import review_queue
    from adverge.runner import mode_handoff

    task_dir = tmp_path / "task"
    task_dir.mkdir()
    mode_handoff.start(task_dir, task_id="task", mode="swarm_reviewer", goal="g")

    def fake_run_stage(*args, **kwargs):
        return {"winner": "opencode", "verification": {"opencode": {
            "pytest": 1, "verification_passed": False,
            "coverage_line": 0.1, "evidence": "x" * 5000}}, "status": "failed"}

    monkeypatch.setattr(swarm_reviewer, "run_stage", fake_run_stage)
    monkeypatch.setattr(swarm_reviewer, "write_final", lambda *a, **k: None)
    config = {"modes": {"swarm_reviewer": {"reviewer": "pi", "max_review_rounds": 1}},
              "agents": [{"id": "pi"}, {"id": "opencode"}]}
    result = swarm_reviewer.run("task", "do it", config, {}, None, None,
                                task_dir=task_dir)
    assert result["accepted"] is False
    assert result["status"] == "failed"
    assert result["verification_passed"] is False
    assert result["review_required"] is True
    item = review_queue.find(task_dir, result["review_item_id"])
    assert item is not None
    assert item["status"] == "pending" and item["version"] == 1
    assert item["task_id"] == "task" and item["evidence"]["failing"]
    assert review_queue.pending(task_dir)
    handoff = mode_handoff.load(task_dir)
    assert any("decide review item" in row for row in handoff["pending"])


def test_review_decision_validates_version_unknown_reason_and_applies_once(client, tmp_path, monkeypatch):
    from adverge.review import review_queue

    tasks = tmp_path / "tasks"
    task_dir = tasks / "t1"
    task_dir.mkdir(parents=True)
    monkeypatch.setattr(service, "TASKS_DIR", tasks)
    item = review_queue.produce(task_dir, item_id="i1", reason="gate", task_id="t1",
                                agent="pi", evidence={"pytest": 1})
    assert item["version"] == 1

    unknown = client.post("/api/v3/review/nope/decision",
                          json={"action": "approve"}, headers=KEY)
    assert unknown.status_code == 404
    missing_reason = client.post("/api/v3/review/i1/decision",
                                 json={"action": "reject"}, headers=KEY)
    assert missing_reason.status_code == 422
    wrong_task = client.post("/api/v3/review/i1/decision",
                             json={"action": "approve", "task_id": "other"},
                             headers=KEY)
    assert wrong_task.status_code == 409
    ok = client.post("/api/v3/review/i1/decision",
                     json={"action": "approve", "actor": "ada", "reason": "ok",
                           "task_id": "t1", "version": 1}, headers=KEY)
    assert ok.status_code == 200, ok.text
    body = ok.json()
    assert body["status"] == "approved" and body["version"] == 2
    assert body["applied"] is False and body["applies_at"] == "next_run_boundary"
    stale = client.post("/api/v3/review/i1/decision",
                        json={"action": "reject", "reason": "changed", "version": 1},
                        headers=KEY)
    assert stale.status_code == 409
    decided = review_queue.find(task_dir, "i1")
    assert decided["actor"] == "ada" and decided["decision_reason"] == "ok"
    assert decided["version"] == 2

    # Boundary consumes the decision once and clears pending.
    consumed = review_queue.apply_decisions(task_dir)
    assert consumed["pending"] == []
    assert [row["id"] for row in consumed["applied"]] == ["i1"]
    again = review_queue.apply_decisions(task_dir)
    assert again["applied"] == [], "a decision is applied once, never repeated"


def test_review_boundary_blocks_until_decided(client, tmp_path, monkeypatch):
    from adverge.review import review_queue

    task_dir = tmp_path / "tasks" / "t1"
    task_dir.mkdir(parents=True)
    review_queue.produce(task_dir, item_id="i1", reason="gate", task_id="t1")
    assert review_queue.apply_decisions(task_dir)["pending"]
    review_queue.decide(task_dir, "i1", "reject", actor="ada", reason="no tests",
                        expected_version=1)
    applied = review_queue.apply_decisions(task_dir)
    assert applied["pending"] == []
    assert applied["applied"][0]["status"] == "rejected"
    assert "Review decisions applied" in review_queue.resume_prefix(applied["applied"])


# ---------------------------------------------------------------- live map
def test_live_map_is_bounded_dom_svg_free_and_escaped(tmp_path):
    import shutil
    import subprocess

    work = (Path(service.REPO_ROOT) / "gui/frontend/surfaces/surface-work.js").read_text(
        encoding="utf-8")
    css = (Path(service.REPO_ROOT) / "gui/frontend/shell/shell.css").read_text(
        encoding="utf-8")
    assert '"data-testid": "workflow-map"' in work
    assert "slice(0, 24)" in work and "slice(0, 40)" in work
    assert "data-shape" in work and 'mapShape(status)' in work
    assert "innerHTML" not in work.split("function workflowMap", 1)[1].split(
        "function workflowView", 1)[0]
    assert "3d" not in work.split("function workflowMap", 1)[1].split(
        "function workflowView", 1)[0].lower()
    assert ".pf-map__shape" in css and ".pf-map__node[data-shape=\"diamond\"]" in css

    node = shutil.which("node")
    if node is None:
        return
    nodes = [{"id": "<script>alert(1)</script>" if i == 0 else "N%d" % i,
              "status": ["completed", "running", "failed", "unknown"][i % 4],
              "kind": "phase", "dependencies": []} for i in range(30)]
    edges = [["N%d" % i, "N%d" % ((i + 1) % 30)] for i in range(60)]
    fixture = tmp_path / "fixtures.json"
    fixture.write_text(json.dumps({"workflow": {
        "nodes": nodes, "edges": edges, "metrics": {"total_nodes": 30}}}),
        encoding="utf-8")
    harness = Path(service.REPO_ROOT) / "tests/work_map_dom_harness.mjs"
    proc = subprocess.run([node, str(harness), str(fixture)],
                          cwd=str(service.REPO_ROOT), capture_output=True, text=True,
                          timeout=120)
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["mapPresent"] is True
    assert payload["transport"] == "live"
    assert payload["workflowRegion"] is True
    assert payload["nodeCount"] == 24, "map must cap nodes"
    assert payload["edgeCount"] == 40, "map must cap edges"
    assert payload["fallbackRows"] == 30, "the table fallback lists every node"
    first = payload["nodes"][0]
    assert first["id"] == "<script>alert(1)</script>"
    assert first["shape"] == "circle" and first["status"] == "completed"
    assert "<script>" in first["text"], "label is rendered as text, not markup"
    assert payload["nodes"][1]["shape"] == "diamond"
    assert payload["nodes"][2]["shape"] == "square"
    assert "\u2192" in payload["edges"][0]
    assert "capped" in payload["mapText"]


def test_orchestrator_boundary_blocks_pending_and_applies_decided_review(tmp_path, monkeypatch):
    from adverge import orchestrator
    from adverge.phases import query_understanding
    from adverge.review import review_queue
    from adverge.runner import mode_handoff
    from adverge.routing import provider_store

    config = json.loads(json.dumps(config_from_disk()))
    monkeypatch.setattr(orchestrator, "validate_config", lambda _c: None)
    monkeypatch.setattr(orchestrator, "validate_pool", lambda _c: None)
    monkeypatch.setattr(orchestrator, "validate_readiness", lambda *a, **k: (True, []))
    monkeypatch.setattr(provider_store, "apply_routing", lambda c: c)
    monkeypatch.setattr(query_understanding, "understand",
                        lambda *a, **k: {"enabled": False})
    calls = []

    def fake_mode(task_id, description, config, session, graph, tracker, **kw):
        calls.append(description)
        return {"task_id": task_id, "mode": "swarm_solo", "status": "completed",
                "winner": "opencode"}

    monkeypatch.setitem(orchestrator.MODES, "swarm_solo", fake_mode)
    base = tmp_path / "tasks"
    task_dir = base / "t1"
    task_dir.mkdir(parents=True)
    review_queue.produce(task_dir, item_id="i1", reason="gate", task_id="t1")
    session = {"mode": "swarm_solo"}

    blocked = orchestrator.run_pipeline("t1", "do the thing", session,
                                        config=config, base_dir=base)
    assert blocked["status"] == "blocked"
    assert blocked["blockers"][0]["code"] == "REVIEW_PENDING"
    assert calls == []
    handoff = mode_handoff.load(task_dir)
    assert any("i1" in row for row in handoff["pending"])

    review_queue.decide(task_dir, "i1", "approve", actor="ada", reason="ok",
                        expected_version=1)
    applied = orchestrator.run_pipeline("t1", "do the thing", session,
                                        config=config, base_dir=base)
    assert applied["status"] == "completed"
    assert len(calls) == 1 and "Review decisions applied" in calls[0]
    handoff = mode_handoff.load(task_dir)
    assert any(row.get("phase") == "review" and row.get("status") == "applied"
               for row in handoff["phases"])
    assert review_queue.apply_decisions(task_dir)["applied"] == []


def config_from_disk():
    from adverge.config_loader import load_global_config
    return load_global_config()


def test_schema_and_provider_doc_do_not_pin_a_vendor_model():
    from adverge.config_loader import load_global_config

    schema = json.loads((Path(service.REPO_ROOT) / "adverge/config.schema.json").read_text(
        encoding="utf-8"))
    backend = schema["properties"]["agents"]["items"]["properties"]["api_backend"]
    assert backend == {"type": "string"}
    assert "deepseek-v4-flash" not in json.dumps(schema)
    providers = (Path(service.REPO_ROOT) / "docs/providers.md").read_text(
        encoding="utf-8")
    assert "api_backend: deepseek-v4-flash" not in providers
    assert "deepseek-v4-flash" not in providers
    for agent in load_global_config().get("agents", []):
        assert not str(agent.get("api_backend") or "").startswith("deepseek")


def test_membership_withdraw_refuses_read_only_state_without_corruption(client, tmp_path):
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        pytest.skip("root bypasses directory write permissions")
    tasks = tmp_path / "tasks"
    root = _membership_task(tasks)
    state = tmp_path / "state"
    state.mkdir(exist_ok=True)
    state.chmod(0o500)
    try:
        response = client.post("/api/v3/membership/t1/pi/withdraw",
                               json={"reason": "stalled"}, headers=KEY)
        assert response.status_code == 503
        assert not (state / "withdrawals.json").exists()
        assert root.is_dir()
    finally:
        state.chmod(0o700)
