"""TUI design plan (PART 430) — pure model, snapshots, keys, auth writes.

These tests extend the original ``tests/test_tui.py`` baseline; they never
require a running service, a terminal, or an LLM.
"""
from __future__ import annotations

import json
import threading
import urllib.error
from types import SimpleNamespace

import pytest

from adverge import tui
from adverge.tui_views import model, panes

AT = 1765071426  # fixed timestamp (2025-12-07 09:37:06 UTC-ish; printed local)


def _base_data():
    return {
        "observability": {
            "measured_at": AT,
            "window_minutes": 1440,
            "bucket_minutes": 60,
            "totals": {"runs": 2, "running": 1, "failed": 1, "interrupted": 0,
                       "events": 3, "artefacts": 1, "phases": 6},
            "flow": [
                {"key": "INGESTION", "label": "Ingest", "total": 1, "completed": 1},
                {"key": "FINAL", "label": "Publish", "total": 1, "completed": 1},
            ],
            "buckets": [{"total": 1}, {"total": 2, "ok": 1}],
            "jobs": [
                {"task_id": "t-0001", "mode": "swarm_convergence",
                 "status": "failed", "phases": 2, "completed": 1,
                 "duration_ms": 24000, "cost_usd": 0.0001},
            ],
            "events": [
                {"at": "2026-11-06T23:47:06Z", "severity": "warn",
                 "kind": "run_finished", "message": "status=failed", "ref": "t-0001"},
            ],
            "checks": [{"mark": "[warn]", "label": "Failed runs", "meta": "1 recorded"}],
            "artefacts": [{"path": "final/stage_output.md", "kind": "final",
                           "bytes": 602, "added_at": "2026-11-06T23:47:06Z"}],
        },
        "health": {"status": "healthy"},
        "queue": {"depth": 0, "max_depth": 100},
        "agents": {"agents": [{"id": "opencode"}]},
        "providers": {"providers": [{
            "id": "qa-gateway", "display_name": "QA Gateway",
            "base_url": "http://127.0.0.1:8800/v1", "api_protocol": "openai-chat",
            "key_state": "present", "model_count": 3,
        }]},
        "routes": {"statuses": {"opencode": {
            "provider_id": "qa-gateway", "key_state": "present",
            "schedulable": True, "source": "workflow"}}},
        "runs": {"runs": [
            {"task_id": "t-0001", "mode": "swarm_convergence", "status": "failed",
             "phases": 2, "completed": 1, "cost_usd": 0.0001, "duration_ms": 24000,
             "progress": [{"node": "INGESTION", "status": "completed"},
                          {"node": "FINAL", "status": "failed"}],
             "checks": {"total": 3, "passed": 2, "failed": 1}},
            {"task_id": "t-0002", "mode": "solo", "status": "completed",
             "phases": 1, "completed": 1, "cost_usd": 0.0,
             "checks": {"total": 2, "passed": 2, "failed": 0}},
        ], "summary": {"runs": 2, "checks": {"passed": 4, "total": 5}}},
        "modes": {"modes": {
            "swarm_convergence": {"label": "Swarm Convergence"},
            "solo": {"label": "Solo"},
        }},
        "agent_plan": {"modes": [{
            "mode": "swarm_convergence", "selected": ["opencode", "pi"],
            "min_agents": 2, "max_agents": 4, "preferred": "opencode",
            "fallback": ["omp"], "expected_calls": 6, "expected_cost_usd": 0.02,
            "warnings": [],
        }]},
        "workspace": {"active_path": "/tmp/peerforge-ws", "observed": True},
        "review_queue": {"items": [{
            "id": "rv-1", "ref": "rv-1", "title": "Check draft", "kind": "review",
            "status": "pending", "task_id": "t-0001", "version": 2,
        }], "total": 1, "status": "pending", "observed": True},
        "review_history": {"items": [{"id": "rv-0", "status": "approved"}], "total": 1},
        "quality_summary": {"verifications": 3, "failed": 1, "lenses": {"tests": 2}},
        "quality_checks": {"checks": [
            {"id": "tool:pytest", "status": "pass", "detail": "found on PATH"},
            {"id": "route:opencode", "status": "fail", "detail": "key not set"},
        ], "observed": True},
        "quality_invariants": {"invariants": [
            {"id": "INV-1", "status": "pass", "statement": "invariant one"},
        ], "ok": True, "observed": True},
        "quality_trend": {"series": [
            {"task_id": "t-0001", "status": "fail", "total": 2, "passed": 1, "rate": 0.5},
        ], "summary": {"runs": 1, "checks": 2, "passed": 1, "failed": 1, "rate": 0.5},
            "observed": True},
        "quality_blind_spots": {"items": [], "observed": False,
                                "note": "no blind-spot store is wired in this build"},
        "quality_calibration": {"items": [], "observed": False,
                                "note": "no calibration samples recorded in this build"},
        "quality_ablation": {"items": [], "observed": False,
                             "note": "no ablation runs recorded in this build"},
        "cost_summary": {
            "window": "all", "total_usd": 0.0123, "spend_usd": 0.0123, "runs": 2,
            "tokens": {"input": 100, "output": 50, "total": 150},
            "modes": [{"mode": "swarm_convergence", "runs": 1, "cost_usd": 0.0123}],
        },
        "cost_budget": {"usd": 5.0},
        "cost_pareto": {"points": [
            {"id": "t-0001", "label": "swarm_convergence", "cost_usd": 0.0123,
             "quality": 0.5},
        ]},
        "config": {"context_field": {"enabled": True, "max_wells": 12, "recall_k": 4}},
        "contract": {"schema": "peerforge-run-contract/1", "states": {}, "aliases": {}},
        "runtime": {"task": "t-0001", "runtime": {
            "owner": "t-0001", "live": 1,
            "units": [{"kind": "subagent", "id": "opencode-1", "state": "running"}],
        }},
        "sources": {"items": [
            {"id": "src-1", "title": "Design notes", "kind": "text",
             "status": "curated", "chars": 120},
        ], "total": 1, "observed": True},
        "local_engines": {"selection": {"engine": "magnitude"},
                          "engines": [{"id": "magnitude", "status": "ready"}]},
        "run_status": {"task_id": "t-0001", "status": "failed",
                       "terminal": True, "cancellable": False},
        "artefacts": {"files": {"generated": [
            {"path": "final/stage_output.md", "bytes": 602, "kind": "final"},
        ]}},
        "at": AT,
        "route_base": "http://localhost:8765/api/v3",
        "auth_source": "env:ADVERGE_API_KEY",
        "error": None,
        "route_errors": {},
    }


def _text(lines):
    return "\n".join(lines)


# ---------------------------------------------------------------- pure model


def test_auth_resolution_env_then_0600_key_file(tmp_path):
    key_file = tmp_path / "api_key"
    key_file.write_text("file-secret-key\n", encoding="utf-8")
    key_file.chmod(0o600)
    env = {"ADVERGE_STATE_DIR": str(tmp_path)}
    auth = model.resolve_auth(env)
    assert auth["key"] == "file-secret-key"
    assert auth["source"].startswith("keyfile:")
    assert auth["state"] == "present"
    assert "file-secret-key" not in model.auth_hint(auth)

    env_with_key = dict(env, ADVERGE_API_KEY="env-key")
    auth_env = model.resolve_auth(env_with_key)
    assert auth_env["key"] == "env-key"
    assert auth_env["source"] == "env:ADVERGE_API_KEY"
    assert "env-key" not in model.auth_hint(auth_env)


def test_cli_helpers_share_the_key_file_resolver(tmp_path, monkeypatch):
    from adverge import cli
    key_file = tmp_path / "api_key"
    key_file.write_text("file-secret-key\n", encoding="utf-8")
    key_file.chmod(0o600)
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path))
    monkeypatch.delenv("ADVERGE_API_KEY", raising=False)
    assert cli.api_key() == "file-secret-key"
    monkeypatch.setenv("ADVERGE_API_KEY", "env-key")
    assert cli.api_key() == "env-key"


def test_auth_ignores_insecure_key_file_and_names_why(tmp_path):
    key_file = tmp_path / "api_key"
    key_file.write_text("readable-secret\n", encoding="utf-8")
    key_file.chmod(0o644)
    auth = model.resolve_auth({"ADVERGE_STATE_DIR": str(tmp_path)})
    assert auth["key"] == ""
    assert auth["state"] == "unset"
    assert auth["file_state"] == "insecure_permissions"
    hint = model.auth_hint(auth)
    assert "not 0600" in hint
    assert "readable-secret" not in hint


def test_error_classification_and_retry_after():
    auth = "ERROR: POST /run -> HTTP 401: {\"detail\":\"Invalid or missing API key\"}"
    info = model.classify_error(auth)
    assert info["kind"] == "auth_required"
    assert info["status"] == 401
    message = model.error_message(auth, {"source": "env:ADVERGE_API_KEY"})
    assert "auth_required" in message
    assert "ADVERGE_API_KEY" in message
    assert "Invalid" not in message or "401" in message

    queue = model.classify_error(
        "ERROR: POST /run -> HTTP 429: {\"error\":\"queue_full\"} [Retry-After: 30]")
    assert queue["kind"] == "queue_full"
    assert queue["retry_after"] == "30"
    qmsg = model.error_message("ERROR: POST /run -> HTTP 429: {\"error\":\"queue_full\"}"
                              " [Retry-After: 30]")
    assert "queue_full" in qmsg and "30" in qmsg

    forbidden = model.classify_error("ERROR: GET /x -> HTTP 403: {\"detail\":\"bad origin\"}")
    assert forbidden["kind"] == "forbidden"
    not_found = model.classify_error("ERROR: POST /stop/t -> HTTP 404: {\"detail\":\"Task not found\"}")
    assert not_found["kind"] == "not_found"
    conflict = model.classify_error("ERROR: POST /stop/t -> HTTP 409: Run is already completed")
    assert conflict["kind"] == "conflict"
    invalid = model.classify_error(
        "ERROR: POST /run -> HTTP 422: {\"detail\":{\"error\":\"E_PLAN_INVALID\",\"detail\":\"bad\"}}")
    assert invalid["kind"] == "invalid_request"
    assert "E_PLAN_INVALID" in invalid["detail"]
    unavailable = model.classify_error("ERROR: PeerForge service not running on http://localhost:8765")
    assert unavailable["kind"] == "service_unavailable"


def test_status_unknown_is_never_mapped_to_ok_or_failed():
    assert model.status_word("winner_selected") == "completed"
    assert model.status_word("something_new") == "unknown"
    facts = model.status_facts("something_new")
    assert facts["state"] == "unknown" and not facts["terminal"]
    assert model.canonical_status("running") == "running"
    assert model.status_facts("running")["cancellable"] is True


def test_next_suggestions_are_deterministic_and_signal_gated():
    data = _base_data()
    suggestion = model.next_suggestion(data)
    assert suggestion["label"] == "Resume last run"
    assert suggestion["source"] == "/api/v3/runs"

    # No failed/interrupted newest run -> review pending.
    data["runs"] = {"runs": [{"task_id": "t-2", "status": "completed"}]}
    assert model.next_suggestion(data)["label"] == "Review pending items"
    # No review -> failed quality checks.
    data["review_queue"] = {"items": []}
    data["quality_summary"] = {"verifications": 2, "failed": 1}
    assert model.next_suggestion(data)["label"] == "Inspect failed checks"
    # No measured signal at all -> no suggestion (never a fabricated one).
    data["quality_summary"] = {"verifications": 2, "failed": 0}
    assert model.next_suggestion(data) is None
    assert model.next_suggestion({}) is None


def test_composer_payload_refuses_blank_long_and_validates_workspace(tmp_path):
    payload, refusal = model.composer_payload("   ")
    assert payload is None and "task_description is required" in refusal
    payload, refusal = model.composer_payload("x" * 20001)
    assert payload is None and "20,000" in refusal
    payload, refusal = model.composer_payload("fix tests", mode="swarm_convergence")
    assert payload == {"task_description": "fix tests", "mode": "swarm_convergence"}
    assert refusal == ""
    good, refusal = model.composer_payload("fix", workspace="/tmp/does-not-exist-peerforge")
    assert good is None and "invalid workspace path" in refusal
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / ".peerforge-workspace.json").write_text("{}", encoding="utf-8")
    good, refusal = model.composer_payload("fix", workspace=str(ws))
    assert refusal == "" and good["workspace"] == str(ws)


def test_submission_gate_locks_when_a_run_is_active():
    data = _base_data()
    data["runs"] = {"runs": [{"task_id": "run-live", "status": "running"}]}
    payload, refusal = model.submission_gate(data, "new task", mode="solo")
    assert payload is None
    assert "active_run_lock" in refusal and "run-live" in refusal
    data["runs"] = {"runs": []}
    payload, refusal = model.submission_gate(data, "new task", mode="ghost")
    assert payload is None and "mode unavailable" in refusal


def test_event_and_log_ring_limits_are_bounded():
    assert model.EVENT_RING_LIMIT == 10000
    assert model.LOG_RING_LIMIT == 2000
    events = []
    dropped_total = 0
    for index in range(10050):
        events, dropped = model.push_bounded(events, {"seq": index},
                                             model.EVENT_RING_LIMIT)
        dropped_total += dropped
    assert len(events) == model.EVENT_RING_LIMIT
    assert dropped_total == 50
    assert events[0]["seq"] == 50 and events[-1]["seq"] == 10049
    logs = []
    for index in range(2050):
        logs, _ = model.push_bounded(logs, "line %d" % index, model.LOG_RING_LIMIT)
    assert len(logs) == model.LOG_RING_LIMIT and logs[0] == "line 50"


def test_bounded_ring_and_sse_parsing():
    rows, dropped = model.push_bounded([], "a", 2)
    assert rows == ["a"] and dropped == 0
    rows, dropped = model.push_bounded(rows, "b", 2)
    rows, dropped = model.push_bounded(rows, "c", 2)
    assert rows == ["b", "c"] and dropped == 1
    assert model.parse_sse_data('data: {"seq": 1, "kind": "run_started"}') == {
        "seq": 1, "kind": "run_started"}
    assert model.parse_sse_data('data: {"type": "heartbeat"}') is None
    assert model.parse_sse_data(": comment") is None
    assert model.parse_sse_data("data: not-json")["type"] == "malformed"
    assert model.stream_end_word("ended") == "stream ended"
    assert model.stream_end_word("404") == "stream unavailable"


def test_activity_indicator_never_claims_hidden_reasoning():
    data = _base_data()
    assert model.activity_indicator(data, {"events": []}) == "activity · idle"
    state = {"events": [{"kind": "run_started"}]}
    assert model.activity_indicator(data, state) == "activity · 1 event(s)"
    assert "thinking reported" in model.activity_indicator(
        data, {"events": [{"kind": "x", "reasoning": "..."}]})


# ------------------------------------------------------------- key contract


def test_preserved_keys_and_provider_overlay_precedence():
    # Base keys stay the same.
    assert model.key_action(ord("1"), {}) == {"action": "surface", "surface": 0}
    assert model.key_action(ord("8"), {}) == {"action": "surface", "surface": 7}
    assert model.key_action(ord("q"), {})["action"] == "quit"
    assert model.key_action(ord("r"), {})["action"] == "refresh"
    assert model.key_action(ord("p"), {})["action"] == "toggle_providers"
    assert model.key_action(ord("c"), {"selected": 2})["action"] == "open_sanitize"
    assert model.key_action(27, {})["action"] == "quit"

    # Provider overlay: s/S select, f fetch, p closes, a/k/d/b/u keep meaning.
    provider = {"view": 1}
    for key, op in ((ord("s"), "select"), (ord("S"), "select"),
                    (ord("f"), "fetch"), (ord("a"), "add"),
                    (ord("k"), "key"), (ord("d"), "delete"),
                    (ord("b"), "bind"), (ord("u"), "unbind")):
        assert model.key_action(key, provider) == {"action": "provider", "op": op}
    assert model.key_action(ord("p"), provider)["action"] == "toggle_providers"
    assert model.key_action(27, provider)["action"] == "toggle_providers"
    # S inside provider never starts a stop.
    assert model.key_action(ord("S"), provider)["action"] != "stop_request"


def test_stop_scope_and_confirmation_only_from_overview_work_runs():
    active_state = {"selected_run_id": "run-1", "selected_run_status": "running"}
    for surface in (0, 1, 4):
        action = model.key_action(ord("S"), dict(active_state, selected=surface))
        assert action == {"action": "stop_request", "surface": surface,
                          "task_id": "run-1", "status": "running"}
    for surface in (2, 3, 5, 6, 7):
        action = model.key_action(ord("S"), dict(active_state, selected=surface))
        assert action["action"] != "stop_request"

    state = {"selected": 4, "selected_run_id": "run-1",
             "selected_run_status": "running"}
    data = _base_data()
    data["runs"] = {"runs": [{"task_id": "run-1", "status": "running"}]}
    action = model.update_state_for_key(state, ord("S"), data)
    assert action["action"] == "ignore" and state["confirm"] == "stop"
    assert state["confirm_task_id"] == "run-1"
    # n cancels without writing; y returns the explicit execute action.
    assert model.update_state_for_key(state, ord("n"), data)["action"] == "ignore"
    assert state["confirm"] == "" and state["message"] == "Stop cancelled; nothing was written."
    model.update_state_for_key(state, ord("S"), data)
    done = model.update_state_for_key(state, ord("y"), data)
    assert done == {"action": "stop_execute", "task_id": "run-1"}


def test_stop_refuses_non_cancellable_run_with_named_conflict():
    data = _base_data()
    data["runs"] = {"runs": [{"task_id": "t-done", "status": "completed"}]}
    state = {"selected": 4, "selected_run_id": "t-done",
             "selected_run_status": "completed"}
    action = model.update_state_for_key(state, ord("S"), data)
    assert action["action"] == "ignore"
    assert "conflict" in state["message"] and "completed" in state["message"]
    assert state["confirm"] == ""


def test_filter_help_palette_and_esc_precedence():
    state = {"selected": 4}
    model.update_state_for_key(state, ord("/"), {})
    assert state["filter_mode"] is True
    model.update_state_for_key(state, "a", {})
    model.update_state_for_key(state, "b", {})
    assert state["filter_text"] == "ab"
    model.update_state_for_key(state, 27, {})
    assert state["filter_mode"] is False and state["filter_text"] == ""

    help_state = {}
    action = model.update_state_for_key(help_state, ord("?"), {})
    assert action["action"] == "open_help" and help_state["overlay"] == "help"
    assert model.update_state_for_key(help_state, 27, {})["action"] == "close_overlay"
    assert help_state["overlay"] == ""

    palette = {}
    model.update_state_for_key(palette, ord(":"), {})
    assert palette["overlay"] == "palette"
    for char in "review":
        model.update_state_for_key(palette, char, {})
    assert palette["palette_query"] == "review"
    action = model.update_state_for_key(palette, 10, {})
    assert action["action"] == "surface" and action["surface"] == 3
    assert palette["selected"] == 3 and palette["overlay"] == ""


def test_tab_accepts_suggestion_and_typing_clears_confirmation():
    data = _base_data()
    state = {"selected": 1, "composer_open": True, "composer_text": "",
             "composer_mode": "swarm_convergence"}
    model.update_state_for_key(state, 9, data)
    assert state["composer_text"] == "Resume last run"
    model.update_state_for_key(state, "x", data)
    assert state["composer_text"] == "Resume last runx"
    model.update_state_for_key(state, 10, data)
    assert state["composer_confirm"] is True
    model.update_state_for_key(state, "y", data)
    assert state["composer_confirm"] is False
    assert state["composer_text"].endswith("y")


# --------------------------------------------------------------- snapshots


def test_frames_are_exact_width_with_no_ansi_at_120x40_and_80x24():
    data = _base_data()
    for width, height in ((120, 40), (80, 24)):
        lines = tui.render_frame(data, width=width, height=height)
        assert len(lines) == height
        assert all(len(line) == width for line in lines)
        text = _text(lines)
        assert "\x1b" not in text
        assert "PeerForge v9.10" in text
        assert "run:" in text and "conn:" in text
        assert "─ prompt" in text and "› " in text
        assert "SURFACES" not in text and "INSPECTOR" not in text
        # Bottom strip keeps connection visible even at 80x24.
        assert "conn:" in lines[-1]
        assert "Enter send" in lines[-2]


def test_frames_are_deterministic_for_the_same_fixture():
    data = _base_data()
    first = tui.render_frame(data, 120, 40, selected=4)
    second = tui.render_frame(data, 120, 40, selected=4)
    assert first == second


def test_overview_preserves_projection_words_and_strips():
    text = _text(tui.render_frame(_base_data(), width=120, height=30))
    assert "─ prompt" in text
    assert "SURFACES" not in text and "INSPECTOR" not in text
    assert "RUNS 2" in text and "FAILED 1" in text
    assert "DATA FLOW" in text and "Ingest 1/1" in text
    assert "EVENT TIMELINE" in text and "RUN JOBS" in text
    assert "EVENT LEDGER" in text
    inspector = "\n".join(tui._surface_focus(
        _base_data(), 120, 60, 0, 0, 0, {})[1])
    assert "HEALTH CHECKS" in inspector and "CELL SOURCES" in inspector


def test_all_eight_surfaces_render_their_contract():
    data = _base_data()
    expected = {
        0: ["OBSERVABILITY", "RUN JOBS", "EVENT LEDGER"],
        1: ["WORK · COMPOSER", "swarm_convergence", "AGENT PLAN", "POST /api/v3/run",
            "NEXT STEP  Resume last run"],
        2: ["SOURCES · LIBRARY", "Design notes", "sanitation check", "read-only"],
        3: ["REVIEW · QUEUE", "rv-1", "Check draft", "a decision"],
        4: ["RUNS · TABLE", "t-0001", "SELECTED", "ACTIVITY", "TABS"],
        5: ["QUALITY · CHECKS", "verifications 3", "failed 1", "TABS"],
        6: ["COST · SPEND", "0.0123", "budget", "PARETO", "t-0001"],
        7: ["SETTINGS · PROVIDERS", "qa-gateway", "HARNESS ROUTES",
            "LOCAL ENGINES", "CONTEXT FIELD", "context_field enabled"],
    }
    for selected, needles in expected.items():
        ui = {"selected": selected, "composer_open": selected == 1,
              "composer_mode": "swarm_convergence", "row": 0,
              "activity_tab": "trace", "quality_tab": "summary"}
        lines = tui.render_frame(data, width=120, height=40, selected=selected, ui=ui)
        text = _text(lines)
        for needle in needles:
            assert needle in text, (selected, needle)
        assert max(len(line) for line in lines) <= 120
        assert "\x1b" not in text


def test_runs_activity_tabs_and_stream_end_fallback():
    data = _base_data()
    data["runs"]["runs"][0]["status"] = "running"
    data["run_status"] = {"task_id": "t-0001", "status": "running"}
    events = [
        {"seq": 0, "at": "2026-11-06T23:47:06Z", "kind": "phase_started",
         "message": "GENERATE started"},
    ]
    ui = {"selected": 4, "composer_mode": "swarm_convergence", "row": 0,
          "activity_tab": "trace", "follow": True, "events": events,
          "dropped_events": 3, "stream_state": "stream ended",
          "stream_message": "stream ended"}
    text = _text(tui.render_frame(data, 120, 40, selected=4, ui=ui))
    assert "phase_started" in text and "dropped 3" in text
    assert "stream ended" in text
    assert "polling /runtime/status" in text
    assert "running" in text and "cancellable:yes" in text

    ui["activity_tab"] = "agents"
    text_agents = _text(tui.render_frame(data, 120, 40, selected=4, ui=ui))
    assert "opencode-1" in text_agents and "runtime units" not in text_agents
    ui["activity_tab"] = "artefacts"
    text_art = _text(tui.render_frame(data, 120, 40, selected=4, ui=ui))
    assert "final/stage_output.md" in text_art
    ui["activity_tab"] = "log"
    text_log = _text(tui.render_frame(data, 120, 40, selected=4, ui=ui))
    assert "GENERATE started" in text_log


def test_quality_drilldowns_in_focus_and_inspector():
    data = _base_data()
    expected = {
        "checks": ["tool:pytest", "route:opencode"],
        "invariants": ["INV-1", "invariant one"],
        "trend": ["t-0001", "rate 0.5"],
        "blind-spots": ["observed: no", "no blind-spot store"],
        "calibration": ["observed: no", "no calibration samples"],
        "ablation": ["observed: no", "no ablation runs"],
    }
    for tab, needles in expected.items():
        ui = {"selected": 5, "quality_tab": tab}
        text = _text(tui.render_frame(data, 120, 40, selected=5, ui=ui))
        for needle in needles:
            assert needle in text, (tab, needle)


def test_error_and_auth_states_name_source_without_secret():
    data = _base_data()
    secret = "super-secret-token-value"
    data["error"] = "auth_required: GET /observability -> HTTP 401 (key source: ADVERGE_API_KEY (environment); writes disabled; fix the key and press r)"
    data["auth_error"] = data["error"]
    data["auth_source"] = "env:ADVERGE_API_KEY"
    text = _text(tui.render_frame(data, 120, 40, selected=0))
    assert "auth_required" in text
    assert "ADVERGE_API_KEY" in text
    assert secret not in text
    ui = {"selected": 1, "composer_open": True, "composer_text": "task",
          "composer_mode": "swarm_convergence"}
    work = _text(tui.render_frame(data, 120, 40, selected=1, ui=ui))
    assert "auth_required" in work


def test_empty_runs_and_unknown_status_and_missing_values():
    data = _base_data()
    data["runs"] = {"runs": [], "summary": {"runs": 0, "checks": {"passed": 0, "total": 0}}}
    data.pop("quality_summary", None)
    data.pop("cost_summary", None)
    data.pop("config", None)
    data["runs"]["runs"] = []
    text = _text(tui.render_frame(data, 120, 40, selected=4,
                                  ui={"selected": 4, "row": 0}))
    assert "No runs recorded yet" in text and "Work" in text
    line = panes.bottom_strip(data, 120, {"selected": 4})
    assert "spend: —" in line
    assert "context: unknown" in line
    # Unknown status never renders as ok/failed.
    data["runs"] = {"runs": [{"task_id": "t-x", "status": "new_weird_word"}]}
    text = _text(tui.render_frame(data, 120, 40, selected=4,
                                  ui={"selected": 4, "row": 0}))
    assert "unknown" in text and "new_weird_word" in text


def test_provider_and_sanitation_frames_preserve_existing_contracts():
    data = _base_data()
    data["sanitize"] = {
        "ok": True, "policy": "keep_newest",
        "counts": {"items": 2, "groups": 1, "relations": 0, "dropped": 1},
        "reclaimable": 21,
        "groups": [{"task": "t1", "group": "exact", "keep": ["/in/new.md"],
                    "drop": [{"id": "/in/old.md", "bytes": 21}],
                    "notify": [], "reclaimable": 21, "automatic": True}],
        "applied": None,
    }
    provider = _text(tui.render_frame(data, 120, 30, view=1))
    assert "PROVIDERS" in provider and "qa-gateway" in provider
    assert "a add" in provider and "k key" in provider and "d delete" in provider
    assert "─ prompt" in provider
    drawer = _text(tui.render_frame(data, 120, 50, view=1, ui={"drawer": True}))
    assert "write-only" in drawer
    sanitation = _text(tui.render_frame(data, 120, 30, view=2))
    assert "SANITATION CHECK" in sanitation and "RECLAIMABLE 21 B" in sanitation
    assert "nothing was deleted" in sanitation
    assert "a add" not in sanitation and "d delete" not in sanitation
    drawer = _text(tui.render_frame(data, 120, 30, view=2, ui={"drawer": True}))
    assert "Writes nothing." in drawer


def test_help_palette_and_resize_warning_render():
    data = _base_data()
    help_text = _text(tui.render_frame(data, 120, 40, ui={"overlay": "help"}))
    for key in ("S", "f", "?", "Ctrl-K", "Tab", "Esc"):
        assert key in help_text
    palette_text = _text(tui.render_frame(
        data, 120, 40, ui={"overlay": "palette", "palette_query": "review"}))
    assert "COMMAND PALETTE" in palette_text and "Review queue" in palette_text
    warning = tui.render_resize_warning(60, 18)
    assert all(len(line) <= 60 for line in warning)
    assert any("TOO SMALL" in line for line in warning)


def test_wide_unicode_cells_do_not_break_borders():
    data = _base_data()
    data["sources"]["items"][0]["title"] = "设计文档 with emoji 🚀 and combining e\u0301"
    lines = tui.render_frame(data, 120, 40, selected=2,
                             ui={"selected": 2, "row": 0})
    assert len(lines) == 40
    assert all(model.cell_width(line) <= 120 for line in lines)
    text = _text(lines)
    assert "─ prompt" in text and "SOURCES · LIBRARY" in text
    assert "│" not in text


def test_inspector_drawer_toggle_below_100_columns():
    data = _base_data()
    plain = _text(tui.render_frame(data, 80, 24, selected=4,
                                   ui={"selected": 4, "drawer": False}))
    drawer = _text(tui.render_frame(data, 80, 24, selected=4,
                                    ui={"selected": 4, "drawer": True}))
    assert "INSPECTOR" not in plain
    assert "Details" in drawer and "SCOPE" in drawer
    assert all(len(line) <= 80 for line in tui.render_frame(
        data, 80, 24, selected=4, ui={"selected": 4, "drawer": True}))


# ------------------------------------------------------- controlled writes


def test_auto_reattach_stream_restarts_active_run_after_reconnect(monkeypatch):
    data = _base_data()
    data["runs"]["runs"].append({
        "task_id": "live-1", "mode": "solo", "status": "running"})
    calls = []
    monkeypatch.setattr(tui, "start_stream",
                        lambda task_id, d, s: calls.append(task_id))
    state = {"selected_run_id": "live-1", "stream_state": "stream ended",
             "row": 0}
    runtime = {"stream_retry_at": 0.0}
    assert tui.auto_reattach_stream(data, state, runtime, now=100.0) is True
    assert calls == ["live-1"]
    assert runtime["stream_retry_at"] == 102.0
    assert tui.auto_reattach_stream(data, state, runtime, now=101.0) is False
    data["error"] = "unreachable"
    runtime["stream_retry_at"] = 0.0
    assert tui.auto_reattach_stream(data, state, runtime, now=110.0) is False


def test_submit_run_success_and_refusals_use_only_the_api(monkeypatch):
    data = _base_data()
    data["runs"] = {"runs": []}
    state = {"composer_text": "fix the bug", "composer_mode": "swarm_convergence",
             "composer_workspace": ""}
    calls = []
    monkeypatch.setattr(tui, "start_stream", lambda task_id, d, s: calls.append(("stream", task_id)))
    monkeypatch.setattr(tui.cli, "api_post",
                        lambda path, payload: calls.append(("post", path, payload)) or {
                            "task_id": "task-new", "status": "queued"})
    message = tui._submit_run(data, state)
    assert calls[0][0] == "post" and calls[0][1] == "/run"
    assert calls[0][2] == {"task_description": "fix the bug", "mode": "swarm_convergence"}
    assert calls[1] == ("stream", "task-new")
    assert "task-new" in message
    assert state["selected"] == 4 and state["selected_run_id"] == "task-new"

    # 422 field refusal is shown with the server's named detail.
    def refuse_422(path, payload):
        raise SystemExit('ERROR: POST /run -> HTTP 422: {"detail":"mode is unavailable"}')
    monkeypatch.setattr(tui.cli, "api_post", refuse_422)
    state["composer_text"] = "fix the bug"
    message = tui._submit_run(data, state)
    assert "invalid_request" in message and "mode is unavailable" in message

    # 429 queue full carries Retry-After; no local retry loop.
    def refuse_429(path, payload):
        raise SystemExit('ERROR: POST /run -> HTTP 429: {"error":"queue_full"} [Retry-After: 30]')
    monkeypatch.setattr(tui.cli, "api_post", refuse_429)
    state["composer_text"] = "fix the bug"
    message = tui._submit_run(data, state)
    assert "queue_full" in message and "30" in message

    # Active run lock refuses before any request.
    data["runs"] = {"runs": [{"task_id": "live-1", "status": "running"}]}
    called = []
    monkeypatch.setattr(tui.cli, "api_post", lambda *a, **k: called.append(1))
    state["composer_text"] = "fix the bug"
    message = tui._submit_run(data, state)
    assert "active_run_lock" in message and not called
    # 401 auth state disables writes without a request.
    data["auth_error"] = "auth_required: bearer key missing"
    data["runs"] = {"runs": []}
    message = tui._submit_run(data, state)
    assert "writes disabled" in message and not called


def test_stop_run_uses_explicit_api_and_names_404_409(monkeypatch):
    data = _base_data()
    calls = []
    monkeypatch.setattr(tui.cli, "api_post",
                        lambda path: calls.append(path) or {
                            "task_id": "t-1", "status": "cancelled", "was": "running"})
    message = tui._stop_run(data, "t-1")
    assert calls == ["/stop/t-1"]
    assert "cancelled" in message
    for code, word in ((404, "not_found"), (409, "conflict")):
        def refuse(path, _code=code):
            raise SystemExit("ERROR: POST /stop/x -> HTTP %d: refused" % _code)
        monkeypatch.setattr(tui.cli, "api_post", refuse)
        message = tui._stop_run(data, "t-1")
        assert word in message


def test_review_decision_requires_word_reason_and_confirmation(monkeypatch):
    data = _base_data()
    state = {"row": 0}
    posted = []
    monkeypatch.setattr(tui.cli, "api_post",
                        lambda path, payload: posted.append((path, payload)) or {
                            "status": "rejected", "receipt": "abc123"})
    answers = iter(["reject", "", "y"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    message = tui._review_decision(None, data, state)
    assert "requires a reason" in message and not posted
    answers = iter(["reject", "not correct", "n"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    message = tui._review_decision(None, data, state)
    assert "cancelled" in message and not posted
    answers = iter(["reject", "not correct", "y"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    message = tui._review_decision(None, data, state)
    assert posted == [("/review/rv-1/decision",
                       {"action": "reject", "reason": "not correct", "version": 2})]
    assert "rejected" in message and "abc123" in message


def test_budget_and_source_writes_require_confirmation(monkeypatch):
    data = _base_data()
    posted = []
    monkeypatch.setattr(tui.cli, "api_post",
                        lambda path, payload: posted.append((path, payload)) or {"usd": 2.5})
    answers = iter(["2.5", "y"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    assert "saved" in tui._edit_budget(None, data)
    assert posted == [("/cost/budget", {"usd": 2.5})]
    answers = iter(["-1"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    assert "non-negative" in tui._edit_budget(None, data)
    answers = iter(["3.0", "n"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    assert "cancelled" in tui._edit_budget(None, data)
    assert len(posted) == 1

    deleted = []
    monkeypatch.setattr(tui.cli, "api_delete", lambda path: deleted.append(path) or {"ok": True})
    answers = iter(["y"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    assert "deleted" in tui._source_delete(None, data, {"row": 0})
    assert deleted == ["/sources/src-1"]
    answers = iter(["n"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    assert "cancelled" in tui._source_delete(None, data, {"row": 0})
    assert len(deleted) == 1


def test_surface_detail_loader_fetches_quality_and_records_route_errors(monkeypatch):
    data = _base_data()
    for key in ("quality_checks", "quality_invariants", "quality_trend",
                "quality_blind_spots", "quality_calibration", "quality_ablation"):
        data.pop(key, None)
    requested = []

    def fake_get(path):
        requested.append(path)
        if path == "/quality/checks":
            raise SystemExit("ERROR: GET /quality/checks -> HTTP 503: unavailable")
        return {"path": path}

    monkeypatch.setattr(tui.cli, "api_get", fake_get)
    tui._load_surface_details(data, {"selected": 5, "quality_tab": "checks"},
                              force=True)
    assert "/quality/checks" in requested and "/quality/ablation" in requested
    assert "quality_checks" not in data
    assert "service_error" in data["route_errors"]["/quality/checks"] or \
        "server_error" in data["route_errors"]["/quality/checks"]


def test_sse_reader_handles_events_heartbeats_and_end(monkeypatch):
    lines = [
        b'data: {"seq": 0, "kind": "run_started", "message": "started"}\n',
        b"\n",
        b'data: {"type": "heartbeat"}\n',
        b'data: {"seq": 1, "kind": "phase_started", "message": "phase one"}\n',
        b"",
    ]

    class FakeResponse:
        def __init__(self):
            self._lines = iter(lines)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def readline(self):
            try:
                return next(self._lines)
            except StopIteration:
                return b""

    monkeypatch.setattr(tui.urllib.request, "urlopen",
                        lambda request, timeout=None: FakeResponse())
    out = tui._queue_mod.Queue(maxsize=100)
    stop = threading.Event()
    tui._sse_reader("t-1", "http://127.0.0.1:8765/api/v3", "secret-key", out, stop)
    items = []
    while not out.empty():
        items.append(out.get_nowait())
    assert ("event", {"seq": 0, "kind": "run_started", "message": "started"}) in items
    assert ("event", {"seq": 1, "kind": "phase_started", "message": "phase one"}) in items
    assert any(kind == "ended" for kind, _ in items)
    assert all("secret-key" not in str(item) for item in items)

    replay = tui._queue_mod.Queue(maxsize=100)
    for item in items:
        replay.put(item)
    state = {"events": [], "log_lines": [], "dropped_events": 0,
             "last_event_seq": -1, "stream_task": "t-1", "stream_queue": replay}
    assert tui._drain_stream({}, state) is True
    assert [event["seq"] for event in state["events"]] == [0, 1]
    assert state["stream_state"] == "stream ended"
    assert state["stream_message"] == "stream ended"


def test_print_once_auth_401_names_source_and_restores_env(monkeypatch, capsys):
    secret = "sekret-env-key"
    monkeypatch.setenv("ADVERGE_API_KEY", secret)

    def refuse():
        raise SystemExit(
            'ERROR: GET /observability -> HTTP 401: {"detail":"Invalid or missing API key"}')

    monkeypatch.setattr(tui, "_fetch", refuse)
    assert tui.main(["--once", "--width", "120", "--height", "40"]) == 0
    out = capsys.readouterr().out
    assert "auth_required" in out
    assert "ADVERGE_API_KEY" in out
    assert secret not in out
    assert "\x1b" not in out
    assert __import__("os").environ.get("ADVERGE_API_KEY") == secret


def test_non_loopback_api_base_is_refused(monkeypatch):
    monkeypatch.setenv("ADVERGE_API_BASE", "http://example.com:8765/api/v3")
    ok, reason, _auth = tui._prepare_network()
    assert ok is False and "non_loopback_base" in reason
    assert tui._is_loopback_base("http://127.0.0.1:8765/api/v3")
    assert tui._is_loopback_base("http://localhost:8765/api/v3")
    assert not tui._is_loopback_base("https://remote.example/api/v3")


# ------------------------------------------- remaining write-path coverage


def test_link_payload_and_local_engine_payload_shapes():
    payload, refusal = model.link_payload(
        "https://a.test, https://b.test\nhttps://c.test", fetch=True)
    assert refusal == ""
    assert payload == {"urls": ["https://a.test", "https://b.test",
                                "https://c.test"], "fetch": True}
    assert model.link_payload(" , ")[0] is None
    many = " ".join("https://x.test/%d" % index for index in range(51))
    assert "at most 50" in model.link_payload(many)[1]

    report = {"engines": [
        {"engine": "magnitude", "available": True,
         "base_url": "http://127.0.0.1:10100/inference",
         "models": ["qwen4"], "model_contexts": {"qwen4": 8192},
         "model_count": 1, "reason": None},
        {"engine": "ollama", "available": False, "reason": "unreachable",
         "models": [], "base_url": "http://127.0.0.1:11434"},
    ]}
    payload, refusal = model.local_engine_payload(report, "Magnitude", "qwen4")
    assert refusal == ""
    assert payload == {"engine": "magnitude", "model": "qwen4",
                       "base_url": "http://127.0.0.1:10100/inference",
                       "context_window": 8192}
    assert "local_engine_unavailable" in model.local_engine_payload(
        report, "ollama", "llama3")[1]
    assert "not reported" in model.local_engine_payload(
        report, "magnitude", "unknown-model")[1]
    assert "unknown engine" in model.local_engine_payload(
        report, "ghost", "m")[1]
    assert model.normalize_engine("llama.cpp") == "llamacpp"


def test_advisory_artifact_selection():
    result = {"task_id": "t-1", "artifacts": [
        {"id": "run-output", "kind": "document", "mime": "text/markdown"},
        {"id": "run-status", "kind": "figure", "mime": "image/svg+xml", "svg": "<svg/>"},
    ]}
    chosen, refusal = model.advisory_artifact(result)
    assert refusal == "" and chosen["id"] == "run-status"
    chosen, refusal = model.advisory_artifact(result, "run-output")
    assert refusal == "" and chosen["id"] == "run-output"
    assert "not_found" in model.advisory_artifact(result, "ghost")[1]
    assert "result_unavailable" in model.advisory_artifact(None)[1]


def test_new_key_bindings_and_palette_commands():
    assert model.key_action(ord("l"), {"selected": 2})["action"] == "source_add_link"
    assert model.key_action(ord("u"), {"selected": 2})["action"] == "source_upload_file"
    assert model.key_action(ord("t"), {"selected": 2,
                                       "detail": "source"})["action"] == "promote_pattern"
    assert model.key_action(9, {"selected": 2,
                                "detail": "source"})["action"] == "cycle_pattern"
    assert model.key_action(ord("v"), {"selected": 4})["action"] == "advisory_review"
    assert model.key_action(ord("e"), {"selected": 7})["action"] == "local_engine_use"
    # Still no conflict with provider overlay precedence.
    assert model.key_action(ord("f"), {"view": 1})["action"] == "provider"
    assert model.key_action(ord("s"), {"view": 1})["action"] == "provider"
    labels = [label for label, _ in model.PALETTE_COMMANDS]
    for needle in ("Sources: add link", "Sources: upload file",
                   "Sources: promote selected pattern",
                   "Runs: advisory artifact review", "Settings: use local engine"):
        assert any(needle in label for label in labels), needle


def test_source_pattern_cycle_and_promote_action():
    data = _base_data()
    data["source_patterns"] = {"items": [
        {"id": "src-1-0", "name": "pattern one", "kind": "method", "status": "candidate"},
        {"id": "src-1-1", "name": "pattern two", "kind": "method", "status": "candidate"},
    ], "source_id": "src-1", "observed": True}
    state = {"selected": 2, "detail": "source", "row": 0, "pattern_row": 0}
    assert model.update_state_for_key(state, 9, data)["action"] == "ignore"
    assert state["pattern_row"] == 1
    action = model.update_state_for_key(state, ord("t"), data)
    assert action == {"action": "promote_pattern", "source_id": "src-1",
                      "pattern_id": "src-1-1"}
    state["pattern_row"] = 0
    action = model.update_state_for_key(state, ord("t"), data)
    assert action["pattern_id"] == "src-1-0"


def test_source_links_write_confirm_and_refusal(monkeypatch):
    data = _base_data()
    posted = []
    monkeypatch.setattr(tui.cli, "api_post",
                        lambda path, payload: posted.append((path, payload)) or {
                            "ok": True, "stored": [{"id": "s1", "duplicate": False}],
                            "rejected": [], "count": 1})
    answers = iter(["https://a.test, https://b.test", "n", "y"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    message = tui._source_add_links(None, data)
    assert posted == [("/sources/links",
                       {"urls": ["https://a.test", "https://b.test"], "fetch": False})]
    assert "added: 1" in message

    posted.clear()
    answers = iter(["https://a.test", "y", "n"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    assert "cancelled" in tui._source_add_links(None, data) and not posted

    monkeypatch.setattr(tui.cli, "api_post",
                        lambda path, payload: {"ok": False, "stored": [],
                                               "rejected": [{"url": "http://127.0.0.1/x",
                                                             "reason": "loopback blocked"}]})
    answers = iter(["http://127.0.0.1/x", "n", "y"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    message = tui._source_add_links(None, data)
    assert "link refused" in message and "loopback blocked" in message
    data["auth_error"] = "auth_required: missing"
    assert "writes disabled" in tui._source_add_links(None, data)


def test_source_upload_file_reads_local_file_and_posts_multipart(tmp_path, monkeypatch):
    data = _base_data()
    target = tmp_path / "note.txt"
    target.write_bytes(b"hello upload")
    calls = []
    monkeypatch.setattr(tui.cli, "api_post_multipart",
                        lambda endpoint, fields=None, files=None: calls.append(
                            (endpoint, fields, files)) or {
                                "ok": True,
                                "sources": [{"id": "src-up", "status": "curated"}],
                                "count": 1, "id": "src-up"})
    answers = iter([str(target), "y"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    message = tui._source_upload_file(None, data)
    assert calls == [("/sources/files", {},
                      [("files", "note.txt", b"hello upload")])]
    assert "src-up" in message and "Uploaded note.txt" in message

    calls.clear()
    answers = iter([str(tmp_path / "missing.txt")])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    assert "not_found" in tui._source_upload_file(None, data) and not calls

    monkeypatch.setattr(tui, "SOURCE_FILE_MAX_BYTES", 4)
    answers = iter([str(target)])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    assert "10MB upload limit" in tui._source_upload_file(None, data) and not calls

    monkeypatch.setattr(tui, "SOURCE_FILE_MAX_BYTES", 10 * 1024 * 1024)
    answers = iter([str(target), "n"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    assert "cancelled" in tui._source_upload_file(None, data) and not calls


def test_cli_api_post_multipart_builds_form_body_without_temp_files(monkeypatch):
    from adverge import cli
    captured = {}

    class _Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b'{"ok": true}'

    def fake_urlopen(request, timeout=None):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        captured["method"] = request.get_method()
        captured["body"] = request.data
        return _Response()

    monkeypatch.setenv("ADVERGE_API_BASE", "http://127.0.0.1:8765/api/v3")
    monkeypatch.setenv("ADVERGE_API_KEY", "form-key")
    monkeypatch.setattr(cli.urllib.request, "urlopen", fake_urlopen)
    result = cli.api_post_multipart("/sources/files", fields={"task_id": "t-9"},
                                    files=[("files", "a.txt", b"abc")])
    assert result == {"ok": True}
    assert captured["method"] == "POST"
    assert captured["headers"]["Content-type"].startswith(
        "multipart/form-data; boundary=")
    assert captured["headers"]["Authorization"] == "Bearer form-key"
    body = captured["body"]
    assert b'name="task_id"' in body and b"t-9" in body
    assert b'name="files"; filename="a.txt"' in body and b"abc" in body


def test_source_promote_pattern_confirms_and_posts(monkeypatch):
    data = _base_data()
    posted = []
    monkeypatch.setattr(tui.cli, "api_post",
                        lambda path, payload: posted.append((path, payload)) or {
                            "ok": True, "source_id": "src-1",
                            "pattern_id": "src-1-0", "state": "promoted"})
    answers = iter(["y"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    message = tui._source_promote_pattern(None, data, "src-1", "src-1-0")
    assert posted == [("/sources/src-1/patterns/src-1-0/promote", {})]
    assert "promoted" in message
    posted.clear()
    answers = iter(["n"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    assert "cancelled" in tui._source_promote_pattern(
        None, data, "src-1", "src-1-0") and not posted
    data["auth_error"] = "auth_required: missing"
    assert "writes disabled" in tui._source_promote_pattern(
        None, data, "src-1", "src-1-0")


def _advisory_data():
    data = _base_data()
    data["runs"]["runs"] = [{"task_id": "t-0001", "status": "completed"}]
    data["result"] = {"task_id": "t-0001", "artifacts": [
        {"id": "run-output", "kind": "document", "mime": "text/markdown",
         "title": "Final output"},
        {"id": "run-status", "kind": "figure", "mime": "image/svg+xml",
         "title": "Run status", "svg": "<svg/>"},
    ], "observed": True}
    return data


def test_advisory_review_and_decision_confirm_and_record(monkeypatch):
    data = _advisory_data()
    state = {"selected": 4, "selected_run_id": "t-0001", "row": 0}
    calls = []

    def fake_post(path, payload):
        calls.append((path, payload))
        if path.endswith("/review"):
            return {"ok": True, "advisory": True, "authorized_action": False,
                    "review": {"ok": True, "results": [
                        {"question": "is it readable?", "answer": "yes",
                         "confidence": 0.9},
                    ]}}
        if path.endswith("/review/decision"):
            return {"ok": True, "recorded": {
                "artifact_id": payload["artifact_id"],
                "decision": payload["decision"], "advisory": True}}
        raise AssertionError(path)

    monkeypatch.setattr(tui.cli, "api_post", fake_post)
    answers = iter(["", "y", "acknowledge", "y"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    message = tui._advisory_review(None, data, state)
    assert calls[0] == ("/result/t-0001/review", {"artifact_id": "run-status"})
    assert calls[1] == ("/result/t-0001/review/decision",
                        {"artifact_id": "run-status", "decision": "acknowledge"})
    assert "recorded" in message and "artifact unchanged" in message
    assert data["advisory_review"]["decision"]["recorded"]["decision"] == "acknowledge"

    calls.clear()
    monkeypatch.setattr(tui.cli, "api_post",
                        lambda path, payload: calls.append((path, payload)) or {
                            "ok": False, "advisory": True, "unavailable": True,
                            "reason": "renderer missing"})
    answers = iter(["run-output", "y"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    message = tui._advisory_review(None, data, state)
    assert "advisory_unavailable" in message and "renderer missing" in message
    assert len(calls) == 1

    calls.clear()
    monkeypatch.setattr(tui.cli, "api_post",
                        lambda path, payload: calls.append((path, payload)) or {
                            "ok": True, "advisory": True, "review": {"results": []}})
    answers = iter(["", "y", "maybe"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    message = tui._advisory_review(None, data, state)
    assert "invalid_request" in message and len(calls) == 1
    answers = iter(["", "n"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    calls.clear()
    assert "cancelled" in tui._advisory_review(None, data, state) and not calls

    data["auth_error"] = "auth_required: missing"
    calls.clear()
    assert "writes disabled" in tui._advisory_review(None, data, state) and not calls


def test_advisory_result_loads_on_artefacts_tab_and_renders(monkeypatch):
    data = _base_data()
    data.pop("result", None)
    requested = []

    def fake_get(path):
        requested.append(path)
        if path == "/result/t-0001":
            return _advisory_data()["result"]
        if path == "/status/t-0001":
            return {"task_id": "t-0001", "status": "completed"}
        if path == "/run/t-0001/artefacts":
            return data.get("artefacts") or {}
        if path == "/membership/t-0001":
            return {"task_id": "t-0001", "observed": False, "members": []}
        raise AssertionError(path)

    monkeypatch.setattr(tui.cli, "api_get", fake_get)
    tui._load_surface_details(data, {"selected": 4, "activity_tab": "artefacts",
                                     "row": 0, "selected_run_id": "t-0001"},
                              force=False)
    assert "/result/t-0001" in requested
    assert data["result"]["task_id"] == "t-0001"
    data["advisory_review"] = {
        "task_id": "t-0001", "artifact_id": "run-status",
        "review": {"ok": True, "advisory": True},
        "decision": {"ok": True, "recorded": {"decision": "dismiss"}},
    }
    text = _text(tui.render_frame(data, 120, 40, selected=4,
                                  ui={"selected": 4, "row": 0,
                                      "activity_tab": "artefacts"}))
    assert "RESULT ARTIFACTS 2" in text
    assert "run-status" in text and "advisory only" in text
    assert "decision dismiss" in text


def _engine_report():
    return {"observed": True, "scanned_at": AT, "engines": [
        {"engine": "magnitude", "label": "Magnitude",
         "base_url": "http://127.0.0.1:10100/inference", "available": True,
         "listening": True, "models": ["qwen4"], "model_count": 1,
         "model_contexts": {"qwen4": 8192}, "context_assumed": [], "reason": None},
        {"engine": "ollama", "label": "Ollama",
         "base_url": "http://127.0.0.1:11434", "available": False,
         "listening": False, "models": [], "model_count": 0,
         "model_contexts": {}, "context_assumed": [], "reason": "unreachable"},
    ], "selection": {"active": None, "models": {}}}


def test_local_engine_use_confirms_payload_and_refusals(monkeypatch):
    data = _base_data()
    data["local_engines"] = _engine_report()
    posted = []
    monkeypatch.setattr(tui.cli, "api_post",
                        lambda path, payload: posted.append((path, payload)) or {
                            "ok": True, "active": {"engine": "magnitude",
                                                   "model": "qwen4"},
                            "applies_to": "next run"})
    answers = iter(["Magnitude", "qwen4", "y"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    message = tui._local_engine_use(None, data)
    assert posted == [("/settings/providers/local-engines/use", {
        "engine": "magnitude", "model": "qwen4",
        "base_url": "http://127.0.0.1:10100/inference",
        "context_window": 8192})]
    assert "magnitude · qwen4" in message and "next run" in message

    posted.clear()
    answers = iter(["ollama", "llama3", "y"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    assert "local_engine_unavailable" in tui._local_engine_use(None, data) and not posted
    answers = iter(["magnitude", "ghost", "y"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    assert "not reported" in tui._local_engine_use(None, data) and not posted
    answers = iter(["magnitude", "qwen4", "n"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    assert "cancelled" in tui._local_engine_use(None, data) and not posted
    data["auth_error"] = "auth_required: missing"
    assert "writes disabled" in tui._local_engine_use(None, data)


def test_settings_renders_real_local_engine_shape_and_sources_detail_patterns():
    data = _base_data()
    data["local_engines"] = _engine_report()
    data["local_engines"]["selection"] = {"active": {
        "engine": "magnitude", "model": "qwen4", "context_window": 8192}}
    settings = _text(tui.render_frame(data, 120, 40, selected=7,
                                      ui={"selected": 7}))
    assert "active magnitude · qwen4 · 8K context" in settings
    assert "magnitude" in settings and "qwen4" in settings
    assert "unavailable — unreachable" in settings
    assert "e  use local engine" in settings

    data["source_patterns"] = {"source_id": "src-1", "observed": True, "items": [
        {"id": "src-1-0", "name": "pattern one", "kind": "method", "evidence": "line 1"},
        {"id": "src-1-1", "name": "pattern two", "kind": "method", "evidence": "line 2"},
    ]}
    data["source_detail"] = {"id": "src-1", "title": "Design notes"}
    sources = _text(tui.render_frame(data, 120, 40, selected=2,
                                     ui={"selected": 2, "row": 0,
                                         "detail": "source", "pattern_row": 1}))
    assert "pattern one" in sources and "> pattern two" in sources
    assert "t promote selected pattern" in sources
    footer = _text(tui.render_frame(data, 120, 40, selected=2,
                                    ui={"selected": 2, "row": 0}))
    assert "l link*" in footer and "u upload file*" in footer


def test_cli_loopback_401_falls_back_to_console_session_cookie(monkeypatch):
    from email.message import Message
    from io import BytesIO
    from urllib.error import HTTPError

    from adverge import cli

    monkeypatch.setenv("ADVERGE_API_BASE", "http://127.0.0.1:9876/api/v3")
    monkeypatch.setattr(cli, "api_key", lambda: "")
    cli._LOOPBACK_COOKIES.clear()
    calls = []

    class _Response:
        def __init__(self, body=b'{"ok": true}', headers=None):
            self._body = body
            self.headers = headers or Message()

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return self._body

    def fake_urlopen(request, timeout=None):
        headers = dict(request.header_items())
        calls.append((request.full_url, headers))
        if request.full_url == "http://127.0.0.1:9876/api/v3/observability" and len(calls) == 1:
            raise HTTPError(request.full_url, 401, "Unauthorized", Message(),
                            BytesIO(b'{"detail":"Invalid or missing API key"}'))
        if request.full_url == "http://127.0.0.1:9876/":
            message = Message()
            message.add_header("Set-Cookie",
                               "pf_console_session=loopback-token; HttpOnly; SameSite=Strict")
            return _Response(b"<html></html>", message)
        return _Response()

    monkeypatch.setattr(cli.urllib.request, "urlopen", fake_urlopen)
    assert cli._request("GET", "/observability") == {"ok": True}
    assert calls[-1][0] == "http://127.0.0.1:9876/api/v3/observability"
    assert calls[-1][1].get("Cookie") == "pf_console_session=loopback-token"
    assert any(url == "http://127.0.0.1:9876/" for url, _ in calls)
