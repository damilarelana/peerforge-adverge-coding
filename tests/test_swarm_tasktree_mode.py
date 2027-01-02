"""The selectable `swarm_tasktree` lead/helper task-tree AC mode."""
from __future__ import annotations

import json
from pathlib import Path

from adverge.modes import registry
from adverge.modes import swarm_tasktree


def _run(tmp_path, task_id, config, complete, session=None):
    return swarm_tasktree.run_swarm_tasktree(
        task_id, "Prove the claim.", config, session or {},
        complete_fn=complete, task_dir=tmp_path / task_id)


def test_mode_is_selectable_ported_and_dispatched():
    from adverge.modes.aliases import label_for, normalize_mode
    from adverge.modes.registry import AC_MODES, PORTED_MODES, SELECTABLE_MODES
    from adverge.orchestrator import MODES

    assert "swarm_tasktree" in PORTED_MODES
    assert "swarm_tasktree" in AC_MODES
    assert "swarm_tasktree" in SELECTABLE_MODES
    rows = {row["id"]: row for row in registry.modes_payload()}
    assert rows["swarm_tasktree"]["ported"] is True
    assert rows["swarm_tasktree"]["selectable"] is True
    assert rows["swarm_tasktree"]["label"] == "Swarm \u00b7 Task Tree"
    assert normalize_mode("task-tree") == "swarm_tasktree"
    assert normalize_mode("task_tree") == "swarm_tasktree"
    assert normalize_mode("tasktree") == "swarm_tasktree"
    assert label_for("tasktree") == "Swarm \u00b7 Task Tree"
    assert MODES["swarm_tasktree"] is swarm_tasktree.run
    assert swarm_tasktree.run is swarm_tasktree.run_swarm_tasktree


def test_lead_plans_helpers_claim_land_and_lead_synthesizes(tmp_path):
    seen = []

    def complete(agent, prompt, system, meta):
        seen.append((meta.get("kind"), agent["name"], prompt, system))
        kind = meta.get("kind")
        if kind == "lead_plan":
            return "STATEMENT: Prove part A\nSTATEMENT: Prove part B\n"
        if kind == "helper":
            board = meta["board"]
            title = board.task(meta["task_id"])["title"]
            assert agent["instructions"] in prompt
            return "RESULT: worked %s" % title
        if kind == "lead_synthesis":
            return "FINAL: both parts proved"
        if kind == "verification":
            return "VERDICT: ACCEPT\nfinal matches the landed work"
        return "PROCEED"

    config = {"modes": {"swarm_tasktree": {
        "lead": {"name": "captain", "instructions": "lead instruction",
                 "system": "lead system"},
        "helpers": [{"name": "h1", "instructions": "helper one instruction"},
                    {"name": "h2", "instructions": "helper two instruction"}],
        "lead_review_every": 0, "max_calls": 12}}}
    result = _run(tmp_path, "tree-basic", config, complete)
    assert result["mode"] == "swarm_tasktree"
    assert result["status"] == "completed"
    assert result["verdict"] == "ACCEPT"
    assert result["lead"] == "captain"
    assert result["helpers"] == ["h1", "h2"]
    assert result["statements"] == ["Prove part A", "Prove part B"]
    assert result["plan_source"] == "lead"
    assert result["resumed"] is False
    progress = result["task_tree"]["progress"]
    assert progress["complete"] is True
    assert progress["landed"] == 3 and progress["total"] == 3
    assert progress["max_depth"] == 1
    assert result["task_tree"]["root"] == "t1"
    assert result["calls_count"] == 5
    kinds = [row[0] for row in seen]
    assert kinds[0] == "lead_plan" and kinds[-2] == "lead_synthesis"
    assert kinds[-1] == "verification"
    assert kinds.count("helper") == 2
    assert {row[1] for row in seen if row[0] == "helper"} == {"h1", "h2"}
    assert any("lead instruction" in prompt for kind, _name, prompt, _system
               in seen if kind == "lead_plan")
    assert any("lead system" == system for kind, _name, _prompt, system in seen
               if kind == "lead_plan")
    final = Path(result["final_output"])
    assert final.name == "verified_result.md"
    assert "FINAL: both parts proved" in final.read_text(encoding="utf-8")
    assert result["verification_passed"] is True
    verification_rows = sorted(
        (tmp_path / "tree-basic" / "verification").glob("*.json"))
    assert len(verification_rows) == 1
    row = json.loads(verification_rows[0].read_text(encoding="utf-8"))
    assert row["verification_passed"] is True
    assert row["content_verification"] is True
    assert row["verdict"] == "ACCEPT"
    board_path = tmp_path / "tree-basic" / "coordination" / "board.json"
    assert board_path.is_file()
    board = json.loads(board_path.read_text(encoding="utf-8"))
    board_kinds = {row["kind"] for row in board["board"]["messages"]}
    assert {"announce", "assign", "notes", "subtasks", "landed"} <= board_kinds
    assert result["task_tree"]["assignments"]
    assert (tmp_path / "tree-basic" / "task_tree" / "results" / "t2.md").is_file()
    saved = json.loads((tmp_path / "tree-basic" / "result.json").read_text(
        encoding="utf-8"))
    assert saved["mode"] == "swarm_tasktree"
    assert saved["status"] == "completed"
    assert saved["agent_plan"]["mode"] == "swarm_tasktree"
    assert saved["agent_plan"]["roles"]["lead"] == "captain"
    assert saved["agent_attempts"]


def test_helper_splits_a_too_large_task_and_parent_rolls_up(tmp_path):
    split_done = {"value": False}

    def complete(agent, prompt, system, meta):
        kind = meta.get("kind")
        if kind == "lead_synthesis":
            return "FINAL: split pieces proved"
        if kind == "verification":
            return "VERDICT: ACCEPT\nfinal matches the landed work"
        if kind == "helper":
            board = meta["board"]
            task = board.task(meta["task_id"])
            if task["title"] == "Hard statement" and not split_done["value"]:
                split_done["value"] = True
                return "NOTE: splitting this piece\nSPLIT: child one | child two"
            return "RESULT: proved %s" % task["title"]
        return "PROCEED"

    config = {"modes": {"swarm_tasktree": {
        "lead": "lead", "helpers": ["h1", "h2"],
        "statements": ["Hard statement"], "lead_review_every": 0,
        "max_calls": 12, "max_depth": 3}}}
    result = _run(tmp_path, "tree-split", config, complete)
    assert result["status"] == "completed"
    progress = result["task_tree"]["progress"]
    assert progress["total"] == 4
    assert progress["landed"] == 4
    assert progress["max_depth"] == 2
    assert result["calls_count"] == 5  # split + two children + synthesis + verify
    board = json.loads((tmp_path / "tree-split" / "coordination"
                        / "board.json").read_text(encoding="utf-8"))
    landed = [row for row in board["board"]["messages"] if row["kind"] == "landed"]
    assert any(row["payload"].get("rollup") is True for row in landed)
    tree = result["task_tree"]["tree"]
    assert tree["children"][0]["title"] == "Hard statement"
    assert len(tree["children"][0]["children"]) == 2


def test_lead_review_announces_reassigns_and_helper_uses_assignment(tmp_path):
    directives = {}

    def complete(agent, prompt, system, meta):
        kind = meta.get("kind")
        if kind == "lead_review":
            board = meta["board"]
            ready = board.ready()
            if ready:
                directives["task"] = ready[0]["id"]
                return ("ANNOUNCE: keep going, time remains\n"
                        "ASSIGN: helper=h2 task=%s\n" % ready[0]["id"])
            return "PROCEED"
        if kind == "helper":
            board = meta["board"]
            return "RESULT: proved %s" % board.task(meta["task_id"])["title"]
        if kind == "lead_synthesis":
            return "FINAL: reassigned work completed"
        if kind == "verification":
            return "VERDICT: ACCEPT\nfinal matches the landed work"
        return "PROCEED"

    seen = {"helpers": []}

    def wrapped(agent, prompt, system, meta):
        if meta.get("kind") == "helper":
            seen["helpers"].append((meta.get("task_id"), agent["name"]))
        return complete(agent, prompt, system, meta)

    config = {"modes": {"swarm_tasktree": {
        "lead": "lead", "helpers": ["h1", "h2"],
        "statements": ["one", "two", "three"],
        "lead_review_every": 1, "max_calls": 20}}}
    result = _run(tmp_path, "tree-review", config, wrapped)
    assert result["status"] == "completed"
    board = json.loads((tmp_path / "tree-review" / "coordination"
                        / "board.json").read_text(encoding="utf-8"))
    announces = [row["payload"].get("text") for row in board["board"]["messages"]
                 if row["kind"] == "announce"]
    assert any("keep going" in str(text) for text in announces)
    assert directives["task"]
    assignments = result["task_tree"]["assignments"]
    assert assignments["h2"]["target"] == directives["task"]
    assert any(task_id == directives["task"] and helper == "h2"
               for task_id, helper in seen["helpers"])


def test_budget_exhaustion_writes_gap_report_and_resume_completes(tmp_path):
    def complete(agent, prompt, system, meta):
        kind = meta.get("kind")
        if kind == "helper":
            board = meta["board"]
            return "RESULT: proved %s" % board.task(meta["task_id"])["title"]
        if kind == "lead_synthesis":
            return "FINAL: resumed and completed"
        if kind == "verification":
            return "VERDICT: ACCEPT\nfinal matches the landed work"
        return "PROCEED"

    config = {"modes": {"swarm_tasktree": {
        "lead": "lead", "helpers": ["h1"],
        "statements": ["first", "second"],
        "lead_review_every": 0, "max_calls": 1}}}
    first = _run(tmp_path, "tree-resume", config, complete)
    assert first["status"] == "exhausted"
    assert first["verdict"] == "REJECT"
    assert first["resumed"] is False
    assert first["budget"]["reason"] == "budget_agent_calls"
    gap = Path(first["final_output"])
    assert gap.name == "gap_report.md" and gap.is_file()
    assert "Unfinished tasks" in gap.read_text(encoding="utf-8")
    assert first["task_tree"]["progress"]["complete"] is False

    resumed_cfg = {"modes": {"swarm_tasktree": dict(
        config["modes"]["swarm_tasktree"], resume=True, max_calls=8)}}
    second = _run(tmp_path, "tree-resume", resumed_cfg, complete)
    assert second["status"] == "completed"
    assert second["verdict"] == "ACCEPT"
    assert second["resumed"] is True
    assert second["task_tree"]["progress"]["complete"] is True
    assert Path(second["final_output"]).name == "verified_result.md"
    assert "FINAL: resumed and completed" in Path(
        second["final_output"]).read_text(encoding="utf-8")


def test_config_agents_form_and_invalid_config_refusals(tmp_path):
    def complete(agent, prompt, system, meta):
        kind = meta.get("kind")
        if kind == "helper":
            return "RESULT: done"
        if kind == "lead_synthesis":
            return "FINAL: done"
        if kind == "verification":
            return "VERDICT: ACCEPT\nfinal matches the landed work"
        return "PROCEED"

    config = {"modes": {"swarm_tasktree": {
        "agents": [{"name": "chief", "role": "helper"},
                   {"name": "boss", "role": "lead"},
                   {"name": "worker", "role": "helper"}],
        "statements": ["only task"], "lead_review_every": 0, "max_calls": 8}}}
    result = _run(tmp_path, "tree-agents", config, complete)
    assert result["status"] == "completed"
    assert result["lead"] == "boss"
    assert result["helpers"] == ["chief", "worker"]

    bad = _run(tmp_path, "tree-bad",
               {"modes": {"swarm_tasktree": {"lead": "lead", "helpers": []}}},
               complete)
    assert bad["status"] == "failed"
    assert bad["error"] == "tasktree_config_invalid"
    both = _run(tmp_path, "tree-both",
                {"modes": {"swarm_tasktree": {
                    "lead": "a", "helpers": ["b"],
                    "agents": [{"name": "x", "role": "lead"}]}}}, complete)
    assert both["status"] == "failed"
    assert both["error"] == "tasktree_config_invalid"


def test_enforced_lead_block_parks_with_review_hold(tmp_path):
    def complete(agent, prompt, system, meta):
        raise AssertionError("blocked lead must not be called")

    def classifier(action):
        if action.get("role") == "lead":
            return {"decision": "block", "category": "policy",
                    "reason": "lead test block"}
        return {"decision": "allow"}

    config = {"modes": {"swarm_tasktree": {
        "lead": "lead", "helpers": ["h1"], "lead_review_every": 0,
        "max_calls": 8}},
        "action_monitor": {"mode": "enforce", "lead": "lead",
                           "fail_closed": True}}
    result = _run(tmp_path, "tree-blocked", config, complete,
                  session={"_action_monitor_classifier": classifier})
    assert result["status"] == "parked"
    assert result["error"] == "monitor_blocked"
    assert result["requires_decision"] is True
    hold = json.loads((tmp_path / "tree-blocked" / ".blocked.json").read_text(
        encoding="utf-8"))
    assert hold["kind"] == "action_monitor"
    assert hold["requires_review"] is True


def test_cancel_marker_stops_tasktree_and_records_cancelled(tmp_path):
    calls = {"n": 0}

    def complete(agent, prompt, system, meta):
        calls["n"] += 1
        if meta.get("kind") == "lead_plan":
            return "STATEMENT: first\nSTATEMENT: second"
        if meta.get("kind") == "helper":
            # Simulate the operator stop marker while the first helper runs.
            (tmp_path / "tree-cancel" / "cancel.requested").write_text(
                "stop\n", encoding="utf-8")
            return "RESULT: one piece"
        return "PROCEED"

    config = {"modes": {"swarm_tasktree": {
        "lead": "lead", "helpers": ["h1"],
        "lead_review_every": 0, "max_calls": 10}}}
    result = _run(tmp_path, "tree-cancel", config, complete)
    assert result["status"] == "cancelled"
    assert result["verdict"] == "REJECT"
    assert result.get("reason") == "operator_stop"
    assert result["task_tree"]["progress"]["complete"] is False


def test_content_verification_rejects_and_preserves_the_unverified_draft(tmp_path):
    def complete(agent, prompt, system, meta):
        kind = meta.get("kind")
        if kind == "lead_plan":
            return "STATEMENT: Prove part A\nSTATEMENT: Prove part B\n"
        if kind == "helper":
            board = meta["board"]
            return "RESULT: worked %s" % board.task(meta["task_id"])["title"]
        if kind == "lead_synthesis":
            return "FINAL: an unsupported claim"
        if kind == "verification":
            return "VERDICT: REJECT\nthe final result omits the landed proof"
        return "PROCEED"

    config = {"modes": {"swarm_tasktree": {
        "lead": "captain", "helpers": ["h1", "h2"],
        "lead_review_every": 0, "max_calls": 12}}}
    result = _run(tmp_path, "tree-rejected", config, complete)

    assert result["status"] == "failed"
    assert result["verdict"] == "REJECT"
    assert result["verification_passed"] is False
    assert "content verification failed" in result["reason"]
    final = Path(result["final_output"])
    assert final.name == "gap_report.md"
    assert "Verdict: REJECT" in final.read_text(encoding="utf-8")
    assert (final.parent / "unverified_result.md").is_file()
    assert not (final.parent / "verified_result.md").exists()
    rows = list((tmp_path / "tree-rejected" / "verification").glob("*.json"))
    assert len(rows) == 1
    payload = json.loads(rows[0].read_text(encoding="utf-8"))
    assert payload["verification_passed"] is False
    assert payload["verdict"] == "REJECT"
    assert payload["reason"]
    assert result["verifier"]
