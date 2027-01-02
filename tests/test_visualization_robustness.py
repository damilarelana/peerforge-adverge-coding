"""Cross-mode visualization robustness: status, artifacts and TUI lanes."""
from __future__ import annotations

import json
from pathlib import Path


def _write(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_phased_run_writes_result_json_and_activity_and_map_read_it(tmp_path):
    from adverge.modes import swarm_phased
    from adverge.observability.run_record import compact
    from adverge.observability.swarm_activity import build_swarm_activity
    from adverge.observability.swarm_map import build_swarm_map

    def fake_stage(sub_id, prompt, index, config, session, graph, tracker, *,
                   base=None, task_dir=None, agents=None, rounds=None,
                   do_critique=True, **kwargs):
        return {"output": "# proof\nthe answer", "passed": True, "error": ""}

    def judge(role, prompt, meta, scope):
        return {"text": "VERDICT: ACCEPT\nre-derived"}

    result = swarm_phased.run_swarm_phased(
        "phased-run", "prove the claim",
        {"modes": {"swarm_phased": {"explorers": 1, "team": 1, "rounds": 1,
                                    "workers": 1}}},
        {}, task_dir=tmp_path / "phased-run", run_stage_fn=fake_stage,
        judge_fn=judge)
    result_path = tmp_path / "phased-run" / "result.json"
    assert result_path.is_file()
    saved = json.loads(result_path.read_text(encoding="utf-8"))
    assert saved["mode"] == "swarm_phased"
    assert saved["status"] == result["status"] == "completed"
    assert saved["verdict"] == "ACCEPT"

    activity = build_swarm_activity(tmp_path, "phased-run")
    assert activity["available"] is True
    assert activity["mode"] == "swarm_phased"
    assert activity["status"] == "completed"
    assert activity["agents"]
    assert {row["phase"] for row in activity["phases"]} >= {
        "explore", "prove", "judge"}

    swarm_map = build_swarm_map(tmp_path, "phased-run")
    assert swarm_map["available"] is True
    assert swarm_map["components"]

    row = compact("phased-run", saved, result_path.stat().st_mtime)
    assert row["mode"] == "swarm_phased"
    assert row["agent_count"] >= 1


def test_tui_knows_tasktree_lane_phase_flags_and_generic_terminal_status():
    from adverge import tui
    from adverge.tui_views import model

    data = {
        "runs": {"runs": [
            {"task_id": "tt-1", "mode": "swarm_tasktree",
             "status": "completed", "phases": 1, "completed": 1,
             "cost_usd": 0.0},
        ], "summary": {"runs": 1, "checks": {"passed": 0, "total": 0}}},
        "run_status": {
            "task_id": "tt-1", "mode": "swarm_tasktree", "status": "completed",
            "lead": "pi", "helpers": ["opencode", "hermes"],
            "roles": {"lead": "pi", "helper-1": "opencode",
                      "helper-2": "hermes"},
            "task_tree": {
                "root": "t1", "path": "coordination/board.json",
                "progress": {"total": 4, "landed": 3, "ready": 1,
                             "max_depth": 2},
            },
        },
        "modes": {"modes": {
            "swarm_tasktree": {"id": "swarm_tasktree",
                               "label": "Swarm · Task Tree",
                               "critique": False, "revise": False,
                               "verify": False, "roles": []},
            "swarm_solo": {"id": "swarm_solo", "label": "Swarm · Solo",
                           "critique": False, "revise": False,
                           "verify": True, "roles": []},
        }},
        "contract": {"schema": "peerforge-run-contract/1", "states": {},
                     "aliases": {}},
    }
    text = "\n".join(tui.render_frame(data, 120, 50, selected=4, ui={}))
    assert "TASK TREE lane" in text
    assert "root:t1" in text and "lead:pi" in text
    assert "opencode,hermes" in text
    assert "landed:3/4" in text
    assert "MODE PHASES  GENERATE" in text

    assert model.mode_phase_text(data, "swarm_solo") == \
        "MODE PHASES  GENERATE → VERIFY"
    assert model.status_word("parked") == "blocked"
    assert model.status_word("exhausted") == "partial"
    assert model.status_facts("parked")["terminal"] is True
    assert model.status_facts("exhausted")["terminal"] is True

    ok, reason = model.composer_mode_available(
        {"modes": {"modes": {"swarm_tasktree": {"label": "Swarm · Task Tree"}}}},
        "swarm_tasktree")
    assert ok is True and reason == ""

    # A parked task-tree run is terminal and cannot be stopped again.
    state = {"selected": 4, "selected_run_id": "tt-1",
             "selected_run_status": "parked"}
    action = model.update_state_for_key(state, ord("S"), data)
    assert action["action"] == "ignore"
    assert "conflict" in state["message"]


def test_status_result_stop_and_recovery_read_generic_terminal_result(
        tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from gui.backend import main as service

    tasks = tmp_path / "tasks"
    task_dir = tasks / "tt-done"
    task_dir.mkdir(parents=True)
    _write(task_dir / "result.json", {
        "task_id": "tt-done", "mode": "swarm_tasktree",
        "status": "completed", "verdict": "ACCEPT",
        "lead": "pi", "helpers": ["opencode"],
        "roles": {"lead": "pi", "helper-1": "opencode"},
        "task_tree": {"path": "coordination/board.json", "root": "t1",
                      "progress": {"complete": True, "landed": 2, "total": 2}},
        "final_output": str(task_dir / "final" / "verified_result.md"),
    })
    (task_dir / "final").mkdir()
    (task_dir / "final" / "verified_result.md").write_text(
        "the final answer\n", encoding="utf-8")

    parked = tasks / "tt-parked"
    parked.mkdir(parents=True)
    _write(parked / "result.json", {
        "task_id": "tt-parked", "mode": "swarm_task_tree".replace(
            "swarm_task_tree", "swarm_tasktree"),
        "status": "parked", "error": "monitor_blocked",
        "requires_decision": True,
        "lead": "lead", "helpers": ["h1"],
    })
    monkeypatch.setattr(service, "TASKS_DIR", tasks)
    monkeypatch.setenv("ADVERGE_API_KEY", "test-key")
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "ledger"))
    service.IDEMPOTENCY.clear()
    with TestClient(service.app) as client:
        status = client.get("/api/v3/status/tt-done")
        assert status.status_code == 200
        payload = status.json()
        assert payload["mode"] == "swarm_tasktree"
        assert payload["lead"] == "pi"
        assert payload["helpers"] == ["opencode"]
        assert payload["roles"]["lead"] == "pi"
        assert payload["task_tree"]["progress"]["complete"] is True
        assert payload["status"] == "completed"

        result = client.get("/api/v3/result/tt-done")
        assert result.status_code == 200
        assert "the final answer" in result.json()["output"]

        parked_status = client.get("/api/v3/status/tt-parked").json()
        assert parked_status["status"] == "parked"
        assert parked_status["terminal"] is True
        assert parked_status["lifecycle"]["state"] == "blocked"
        assert parked_status["requires_decision"] is True

        stopped = client.post("/api/v3/stop/tt-done",
                              headers={"Authorization": "Bearer test-key"})
        assert stopped.status_code == 409
        stopped_parked = client.post(
            "/api/v3/stop/tt-parked",
            headers={"Authorization": "Bearer test-key"})
        assert stopped_parked.status_code == 409
        # Recovery must not requeue terminal results or a parked hold.
        assert service._queue().recover_and_restart()["requeued"] == 0
