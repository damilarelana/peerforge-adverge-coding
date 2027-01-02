"""Comprehensive deterministic feature tests for the coding TUI.

Covers the reviewed design plan's full surface/keyboard/security matrix with
isolated fixtures, fake curses objects and ephemeral loopback HTTP servers.
No live service state is mutated.
"""
from __future__ import annotations

import io
import json
import os
import pty
import select
import signal
import subprocess
import sys
import threading
import time
from email.message import Message
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError

import pytest

from adverge import cli, tui
from adverge.tui_views import model, panes

from test_tui_plan import (AT, _advisory_data, _base_data, _engine_report,
                           _text)


# ------------------------------------------------------------------ fakes


class _FakeScreen:
    def __init__(self, keys=None, size=(24, 80)):
        self.keys = list(keys or [])
        self.size = size
        self.frames = []
        self.current = []
        self.refreshes = 0
        self.input_calls = 0

    def getmaxyx(self):
        return self.size

    def erase(self):
        self.current = []

    def addnstr(self, y, x, text, n, attr=0):
        self.current.append(text)

    def refresh(self):
        self.frames.append("\n".join(self.current))
        self.refreshes += 1

    def nodelay(self, _flag):
        return None

    def keypad(self, _flag):
        return None

    def getch(self):
        self.input_calls += 1
        if not self.keys:
            return -1
        item = self.keys.pop(0)
        if callable(item):
            return item()
        return item


class _FakeCurses:
    error = Exception
    KEY_RESIZE = 410
    A_DIM = 2
    A_BOLD = 1
    COLOR_BLACK = 0
    COLOR_RED = 1
    COLOR_GREEN = 2
    COLOR_YELLOW = 3
    COLOR_CYAN = 4

    def __init__(self, screen):
        self.screen = screen
        self.curs_set_calls = []
        self.echo_calls = []
        self.noecho_calls = []
        self.resized = []

    def wrapper(self, func):
        return func(self.screen)

    def curs_set(self, value):
        self.curs_set_calls.append(value)

    def noecho(self):
        self.noecho_calls.append("noecho")

    def echo(self):
        self.echo_calls.append("echo")

    def has_colors(self):
        return False

    def is_term_resized(self, lines, cols):
        return (lines, cols) != self.screen.size

    def resizeterm(self, lines, cols):
        self.resized.append((lines, cols))


def _fake_prompt_curses(events, answer=b"secret-value"):
    fake = _FakeCurses(_FakeScreen())

    class _PromptScreen:
        def __init__(self):
            self.written = []

        def getmaxyx(self):
            return (24, 80)

        def nodelay(self, _flag):
            pass

        def move(self, *_args):
            pass

        def clrtoeol(self):
            pass

        def addnstr(self, *_args):
            pass

        def refresh(self):
            pass

        def getstr(self, *_args):
            events.append("getstr")
            return answer

    fake_screen = _PromptScreen()
    fake.wrapper = lambda func: func(fake_screen)
    # _prompt imports curses directly; sys.modules is patched by the caller.
    return fake


# ------------------------------------------------------- keys / precedence


def test_real_curses_arrow_codes_dispatch_and_sanitation_p_toggles_provider():
    # Linux ncurses codes: KEY_DOWN 258, KEY_UP 259, KEY_LEFT 260, RIGHT 261.
    assert model.key_action(259, {"view": 1}) == {"action": "provider_move", "delta": -1}
    assert model.key_action(258, {"view": 1}) == {"action": "provider_move", "delta": 1}
    assert model.key_action(259, {}) == {"action": "move", "delta": -1}
    assert model.key_action(258, {}) == {"action": "move", "delta": 1}
    assert model.key_action(ord("p"), {"view": 2})["action"] == "toggle_providers"
    assert model.key_action(ord("q"), {"overlay": "help"})["action"] == "quit"
    # Composer mode arrows cycle modes with real key codes.
    state = {"selected": 1, "composer_open": True, "composer_text": "seed",
             "composer_focus": "mode", "composer_mode": "swarm_convergence"}
    action = model.key_action(261, state)
    assert action == {"action": "composer_mode", "delta": 1}
    action = model.key_action(260, state)
    assert action == {"action": "composer_mode", "delta": -1}


def test_help_and_palette_full_keyboard_navigation():
    help_state = {}
    model.update_state_for_key(help_state, ord("?"), _base_data())
    assert help_state["overlay"] == "help"
    assert model.key_action(ord("?"), {"overlay": "help"})["action"] == "close_overlay"
    assert model.key_action(ord("q"), {"overlay": "help"})["action"] == "quit"

    state = {}
    model.update_state_for_key(state, ord(":"), _base_data())
    assert state["overlay"] == "palette"
    # Arrow navigation clamps; query narrows commands.
    for char in "local":
        model.update_state_for_key(state, char, _base_data())
    assert state["palette_query"] == "local"
    matches = model.palette_rows("local")
    assert any("local engine" in label for label, _ in matches)
    model.update_state_for_key(state, 258, _base_data())  # KEY_DOWN
    action = model.update_state_for_key(state, 10, _base_data())
    assert action["action"] == "local_engine_use"
    assert state["overlay"] == ""


def test_filter_selects_the_filtered_run_and_renders_only_it():
    data = _base_data()
    ui = {"selected": 4, "row": 0, "filter_text": "t-0002"}
    text = _text(tui.render_frame(data, 120, 40, selected=4, ui=ui))
    assert "SELECTED  t-0002" in text
    assert "t-0001" not in text
    assert "RUNS · TABLE" in text


def test_filtering_runs_syncs_selected_run_for_stop_and_hides_stale_detail():
    data = _base_data()
    data["runs"]["runs"][1]["status"] = "running"
    state = {"selected": 4, "filter_mode": True, "filter_text": "t-000",
             "row": 0, "selected_run_id": "t-0001",
             "selected_run_status": "failed"}
    model.update_state_for_key(state, "2", data)
    assert state["filter_text"] == "t-0002"
    assert state["selected_run_id"] == "t-0002"
    assert state["selected_run_status"] == "running"
    model.update_state_for_key(state, 10, data)  # Enter exits filter capture
    assert state["filter_mode"] is False
    action = model.key_action(ord("S"), state)
    assert action["action"] == "stop_request" and action["task_id"] == "t-0002"
    # A stale status/membership payload for another run is not rendered.
    data["run_status"] = {"task_id": "t-0001", "status": "failed"}
    data["membership"] = {"task_id": "t-0001", "observed": True,
                          "members": [{"agent_id": "stale"}]}
    ui = {"selected": 4, "row": 0, "filter_text": "t-0002"}
    text = _text(tui.render_frame(data, 120, 40, selected=4, ui=ui))
    assert "stale" not in text
    assert "contract /api/v3/status" not in text


def test_stale_source_and_review_detail_are_not_rendered_for_another_row():
    data = _base_data()
    data["sources"] = {"items": [{"id": "src-1", "title": "one"},
                                 {"id": "src-2", "title": "two"}]}
    data["source_detail"] = {"id": "src-1", "title": "STALE SOURCE"}
    text = _text(tui.render_frame(
        data, 120, 40, selected=2,
        ui={"selected": 2, "detail": "source", "row": 1}))
    assert "STALE SOURCE" not in text
    assert "not loaded" in text

    data["review_queue"] = {"items": [{"id": "rv-1", "title": "one"},
                                      {"id": "rv-2", "title": "two"}]}
    data["review_item"] = {"id": "rv-1", "version": 1, "title": "STALE REVIEW"}
    text = _text(tui.render_frame(
        data, 120, 40, selected=3,
        ui={"selected": 3, "detail": "review", "row": 1}))
    assert "STALE REVIEW" not in text


def test_filtered_review_decision_and_source_delete_target_the_visible_row(monkeypatch):
    data = _base_data()
    data["review_queue"] = {"items": [
        {"id": "rv-1", "title": "one", "status": "pending", "version": 1},
        {"id": "rv-2", "title": "two", "status": "pending", "version": 7},
    ]}
    posted = []
    monkeypatch.setattr(tui.cli, "api_post",
                        lambda path, payload: posted.append((path, payload)) or {
                            "status": "approved", "receipt": "r"})
    state = {"row": 0, "filter_text": "rv-2", "selected": 3}
    answers = iter(["approve", "y"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    message = tui._review_decision(None, data, state)
    assert posted == [("/review/rv-2/decision",
                       {"action": "approve", "reason": "", "version": 7})]
    assert "rv-2" in message

    data["sources"] = {"items": [
        {"id": "src-1", "title": "one"},
        {"id": "src-2", "title": "two"},
    ]}
    deleted = []
    monkeypatch.setattr(tui.cli, "api_delete",
                        lambda path: deleted.append(path) or {"ok": True})
    answers = iter(["y"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    message = tui._source_delete(None, data, {"row": 0, "filter_text": "two"})
    assert deleted == ["/sources/src-2"]
    assert "src-2" in message


def test_filtered_detail_loader_uses_the_visible_source_and_review_item(monkeypatch):
    data = _base_data()
    data["sources"] = {"items": [{"id": "src-1"}, {"id": "src-2"}]}
    data["review_queue"] = {"items": [{"id": "rv-1"}, {"id": "rv-2"}]}
    requested = []

    def fake_get(path):
        requested.append(path)
        if path.startswith("/sources/"):
            return {"id": path.split("/")[2].split("?")[0]}
        if path.startswith("/review/"):
            return {"id": path.split("/")[2]}
        return {"items": [], "observed": True}

    monkeypatch.setattr(tui.cli, "api_get", fake_get)
    tui._load_surface_details(
        data, {"selected": 2, "detail": "source", "row": 0,
               "filter_text": "src-2"}, force=True)
    assert "/sources/src-2" in requested
    assert data["source_detail"]["id"] == "src-2"

    requested.clear()
    tui._load_surface_details(
        data, {"selected": 3, "detail": "review", "row": 0,
               "filter_text": "rv-2"}, force=True)
    assert "/review/rv-2" in requested
    assert data["review_item"]["id"] == "rv-2"


# --------------------------------------------------- provider overlay / keys


def test_provider_overlay_all_writes_confirmation_and_secret_redaction(monkeypatch):
    calls = []
    monkeypatch.setattr(tui.cli, "api_post",
                        lambda path, payload: calls.append(("post", path, payload)) or {
                            "provider": {"id": "acme", "key_state": "present"}})
    monkeypatch.setattr(tui.cli, "api_put",
                        lambda path, payload: calls.append(("put", path, payload)) or {})
    monkeypatch.setattr(tui.cli, "api_delete",
                        lambda path: calls.append(("delete", path)) or {"ok": True})

    # Add: hidden key travels only in the request body, never in the message.
    answers = iter(["acme", "Acme", "http://127.0.0.1:8800/v1",
                    "openai-chat", "sk-add-secret", "m1"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    message = tui._provider_add(None)
    assert calls[0][0] == "post" and calls[0][1] == "/settings/providers"
    payload = calls[0][2]
    assert payload["api_key"] == "sk-add-secret"
    assert payload["key_required"] is True
    assert "sk-add-secret" not in message
    # Blank id cancels without a request.
    calls.clear()
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: "")
    assert "cancelled" in tui._provider_add(None) and not calls

    # Key update: hidden prompt, write-only PUT, no echo in message.
    secret = "sk-key-secret"
    monkeypatch.setattr(tui, "_prompt",
                        lambda *a, **k: secret if k.get("secret") else "rec-1")
    calls.clear()
    message = tui._provider_key(None, "rec-1")
    assert calls == [("put", "/settings/providers/rec-1", {"api_key": secret})]
    assert secret not in message and "not echoed" in message
    calls.clear()
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: "")
    assert "unchanged" in tui._provider_key(None, "rec-1") and not calls

    # Delete: y/N confirmation, force=1 visible in the API call.
    calls.clear()
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: "n")
    assert "cancelled" in tui._provider_delete(None, "rec-1") and not calls
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: "y")
    assert "deleted" in tui._provider_delete(None, "rec-1")
    assert calls == [("delete", "/settings/providers/rec-1?force=1")]

    # Bind writes one harness mapping; cancel on blank harness writes nothing.
    calls.clear()
    answers = iter(["opencode", "rec-1", "m1"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    assert "bound to" in tui._provider_bind(None)
    assert calls == [("put", "/settings/mappings/opencode",
                      {"provider_id": "rec-1", "model_id": "m1", "enabled": True})]
    calls.clear()
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: "")
    assert "cancelled" in tui._provider_bind(None) and not calls

    # Unbind writes one mapping delete; cancel writes nothing.
    calls.clear()
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: "opencode")
    assert "default" in tui._provider_unbind(None)
    assert calls == [("delete", "/settings/mappings/opencode")]
    calls.clear()
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: "")
    assert "cancelled" in tui._provider_unbind(None) and not calls

    # Provider frame never prints key values even if a payload carries one.
    data = _base_data()
    data["providers"]["providers"][0]["api_key"] = "sk-should-not-render"
    frame = _text(tui.render_frame(data, 120, 40, view=1))
    assert "sk-should-not-render" not in frame
    assert "key       present" in frame or "present" in frame


def test_prompt_secret_disables_echo_and_restores_terminal(monkeypatch):
    events = []
    fake = _fake_prompt_curses(events)
    monkeypatch.setitem(sys.modules, "curses", fake)

    class _PromptScreen:
        def getmaxyx(self):
            return (24, 80)

        def nodelay(self, _flag):
            pass

        def move(self, *_args):
            pass

        def clrtoeol(self):
            pass

        def addnstr(self, *_args):
            pass

        def refresh(self):
            pass

        def getstr(self, *_args):
            events.append("getstr")
            return b"secret-value"

    result = tui._prompt(_PromptScreen(), "API key: ", secret=True)
    assert result == "secret-value"
    assert events == ["getstr"]
    assert fake.noecho_calls
    assert not fake.echo_calls
    assert fake.curs_set_calls == [1, 0]


# -------------------------------------------------------- error/non-TTY/once


@pytest.mark.parametrize(("error", "needle"), [
    ("ERROR: GET /observability -> HTTP 401: {\"detail\":\"Invalid or missing API key\"}",
     "auth_required"),
    ("ERROR: GET /observability -> HTTP 403: {\"detail\":\"bad origin\"}", "forbidden"),
    ("ERROR: POST /run -> HTTP 422: {\"detail\":\"task_description is required\"}",
     "invalid_request"),
    ("ERROR: POST /run -> HTTP 429: {\"error\":\"queue_full\"} [Retry-After: 30]",
     "queue_full"),
    ("ERROR: GET /observability -> HTTP 503: service unavailable", "server_error"),
])
def test_once_named_error_states_have_no_ansi_or_secret(monkeypatch, capsys, error, needle):
    def refuse():
        raise SystemExit(error)
    monkeypatch.setattr(tui, "_fetch", refuse)
    assert tui.main(["--once", "--width", "120", "--height", "40"]) == 0
    out = capsys.readouterr().out
    assert needle in out
    assert "\x1b" not in out
    assert "Traceback" not in out


def test_non_tty_without_once_renders_snapshot_and_exits_zero(monkeypatch):
    monkeypatch.setattr(tui, "_fetch", lambda: _base_data())
    out = io.StringIO()
    monkeypatch.setattr(tui.sys, "stdout", out)
    out.isatty = lambda: False  # type: ignore[attr-defined]
    assert tui.main(["--width", "120", "--height", "40"]) == 0
    text = out.getvalue()
    assert "─ prompt" in text and "› " in text
    assert "SURFACES" not in text and "INSPECTOR" not in text
    assert "\x1b" not in text


def test_once_provider_and_sanitation_snapshots_at_80x24_are_stable(monkeypatch, capsys):
    data = _base_data()
    data["sanitize"] = {
        "ok": True, "policy": "keep_newest",
        "counts": {"items": 1, "groups": 0, "relations": 0, "dropped": 0},
        "reclaimable": 0, "groups": [], "applied": None,
    }
    monkeypatch.setattr(tui, "_fetch", lambda: data)
    monkeypatch.setattr(tui, "_fetch_sanitize", lambda: data["sanitize"])
    assert tui.main(["--once", "--view", "providers", "--width", "80",
                     "--height", "24"]) == 0
    providers = capsys.readouterr().out
    assert "PROVIDERS" in providers and "qa-gateway" in providers
    assert all(len(line) == 80 for line in providers.splitlines())
    assert "\x1b" not in providers

    assert tui.main(["--once", "--view", "sanitize", "--width", "80",
                     "--height", "24"]) == 0
    sanitation = capsys.readouterr().out
    assert "SANITATION CHECK" in sanitation and "nothing was deleted" in sanitation
    assert all(len(line) == 80 for line in sanitation.splitlines())
    assert "\x1b" not in sanitation


def test_narrow_render_clips_and_resize_warning_renders():
    lines = tui.render_frame(_base_data(), width=62, height=24)
    assert all(model.cell_width(line) <= 62 for line in lines)
    assert len(lines) <= 24
    warning = tui.render_resize_warning(60, 18)
    assert all(len(line) <= 60 for line in warning)
    assert "TERMINAL TOO SMALL" in _text(warning)


def test_fake_curses_run_handles_keys_and_sigwinch_resize(monkeypatch):
    data = _base_data()
    monkeypatch.setattr(tui, "_fetch", lambda: data)
    screen = _FakeScreen(size=(30, 120))
    fake = _FakeCurses(screen)

    def trigger_sigwinch():
        screen.size = (18, 60)
        os.kill(os.getpid(), signal.SIGWINCH)
        return -1

    screen.keys = [trigger_sigwinch, -1, ord("q")]
    monkeypatch.setitem(sys.modules, "curses", fake)
    rc = tui.run(interval=5.0)
    assert rc == 0
    assert fake.curs_set_calls[0] == 0
    assert screen.refreshes >= 1
    assert any("PeerForge v9.10" in frame for frame in screen.frames)
    assert any("TERMINAL TOO SMALL" in frame for frame in screen.frames)
    # The SIGWINCH path redrew and the terminal was restored on exit.
    assert fake.curs_set_calls[-1] == 0


def test_run_handles_ctrl_c_cleanly(monkeypatch):
    """Ctrl-C quits with status 0 and no traceback (documented in HELP)."""
    screen = _FakeScreen(keys=[], size=(30, 120))
    fake = _FakeCurses(screen)

    def interrupt(_func):
        raise KeyboardInterrupt

    fake.wrapper = interrupt
    monkeypatch.setitem(sys.modules, "curses", fake)
    assert tui.run(interval=5.0) == 0


def test_fake_curses_key_resize_and_provider_overlay_escape(monkeypatch):
    data = _base_data()
    monkeypatch.setattr(tui, "_fetch", lambda: data)
    screen = _FakeScreen(keys=[ord("p"), 27, 410, ord("q")], size=(30, 120))
    fake = _FakeCurses(screen)
    monkeypatch.setitem(sys.modules, "curses", fake)
    assert tui.run(interval=5.0) == 0
    assert screen.refreshes >= 1
    assert any("PROVIDERS" in frame for frame in screen.frames)
    assert any("─ prompt" in frame for frame in screen.frames)


# -------------------------------------------------------------- sources


def test_source_add_text_confirm_and_cancel(monkeypatch):
    data = _base_data()
    posted = []
    monkeypatch.setattr(tui.cli, "api_post",
                        lambda path, payload: posted.append((path, payload)) or {
                            "id": "src-new", "status": "curated"})
    answers = iter(["New note", "body text", "y"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    message = tui._source_add(None, data)
    assert posted == [("/sources/text",
                       {"title": "New note", "body": "body text"})]
    assert "src-new" in message
    posted.clear()
    answers = iter(["New note", "body text", "n"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    assert "cancelled" in tui._source_add(None, data) and not posted


def test_source_pattern_loader_and_named_route_error_rendering(monkeypatch):
    data = _base_data()
    data["sources"] = {"items": [{"id": "src-1"}]}
    requested = []

    def fake_get(path):
        requested.append(path)
        if path == "/sources/src-1":
            return {"id": "src-1", "title": "Doc"}
        if path.startswith("/sources/src-1/patterns"):
            return {"source_id": "src-1", "observed": True, "items": [
                {"id": "src-1-0", "name": "pat", "kind": "method"}]}
        raise AssertionError(path)

    monkeypatch.setattr(tui.cli, "api_get", fake_get)
    tui._load_surface_details(
        data, {"selected": 2, "detail": "source", "row": 0}, force=True)
    assert "/sources/src-1" in requested and "/sources/src-1/patterns?page_size=50" in requested
    assert data["source_patterns"]["items"][0]["name"] == "pat"

    # A failing quality drill-down keeps its named refusal visible.
    data["quality_checks"] = None
    data["route_errors"] = {"/quality/checks": "server_error: HTTP 503 down"}
    text = _text(tui.render_frame(data, 120, 40, selected=5,
                                  ui={"selected": 5, "quality_tab": "checks"}))
    assert "server_error: HTTP 503" in text

    # A failing sources route shows its named reason in the focus pane.
    data["sources"] = None
    data["route_errors"] = {"/sources": "server_error: HTTP 503 library down"}
    text = _text(tui.render_frame(data, 120, 40, selected=2,
                                  ui={"selected": 2}))
    assert "server_error: HTTP 503 library down" in text


def test_source_sanitation_is_read_only_even_with_auth_error(monkeypatch):
    calls = []
    monkeypatch.setattr(tui.cli, "api_get",
                        lambda path: calls.append(path) or {
                            "error": "auth_required", "policy": "keep_newest"})
    report = tui._fetch_sanitize()
    assert calls == ["/system/sanitize?policy=keep_newest"]
    assert report["policy"] == "keep_newest"


# --------------------------------------------------------------- composer


def test_composer_mode_cycle_plan_confirm_and_render_missing_plan():
    data = _base_data()
    state = {"selected": 1, "composer_open": True, "composer_text": "task",
             "composer_mode": "swarm_convergence", "composer_focus": "task",
             "composer_workspace": ""}
    # Tab cycles focus when text exists; right/left cycles reported modes.
    model.update_state_for_key(state, 9, data)
    assert state["composer_focus"] == "mode"
    action = model.update_state_for_key(state, 261, data)
    assert action["action"] == "composer_mode"
    assert state["composer_mode"] == "solo"
    action = model.update_state_for_key(state, 260, data)
    assert state["composer_mode"] == "swarm_convergence"
    state["composer_focus"] = "task"
    action = model.update_state_for_key(state, 10, data)
    assert action["action"] == "composer_plan" and state["composer_confirm"] is True
    action = model.update_state_for_key(state, 10, data)
    assert action["action"] == "composer_submit"

    # No plan payload renders a missing-value marker, not a fabricated fact.
    bare = _base_data()
    bare.pop("agent_plan")
    text = _text(tui.render_frame(bare, 120, 40, selected=1, ui=state))
    assert "AGENT PLAN" in text and "no plan reported" in text
    assert "POST /api/v3/run payload" in text


def test_active_run_lock_renders_and_never_dispatches_second_run(monkeypatch):
    data = _base_data()
    data["runs"] = {"runs": [{"task_id": "live-1", "status": "running"}]}
    state = {"composer_text": "another task", "composer_mode": "swarm_convergence",
             "composer_workspace": ""}
    called = []
    monkeypatch.setattr(tui.cli, "api_post", lambda *a, **k: called.append(1))
    message = tui._submit_run(data, state)
    assert "active_run_lock" in message and not called
    text = _text(tui.render_frame(
        data, 120, 40, selected=1,
        ui={"selected": 1, "composer_open": True, "composer_text": "another",
            "composer_mode": "swarm_convergence"}))
    assert "ACTIVE RUN" in text and "live-1" in text


# --------------------------------------------------------------- review


def test_review_queue_history_detail_and_decision_render(monkeypatch):
    data = _base_data()
    data["review_queue"]["items"] = [
        {"id": "rv-1", "title": "Review this", "status": "pending",
         "task_id": "t-0001", "version": 2},
    ]
    data["review_history"] = {"items": [{"id": "rv-0", "status": "approved"}],
                              "total": 1}
    data["review_item"] = {"id": "rv-1", "version": 2, "status": "pending",
                           "task_id": "t-0001"}
    ui = {"selected": 3, "row": 0, "detail": "review"}
    text = _text(tui.render_frame(data, 120, 40, selected=3, ui=ui))
    assert "REVIEW · QUEUE" in text and "rv-1" in text
    assert "History: 1 item(s)" in text
    assert "DETAIL (from /review/{id})" in text
    assert "v advisory result*" in text

    # Review detail opens advisory review for that item's task, not the run table.
    assert model.key_action(ord("v"), {"selected": 3,
                                       "detail": "review"})["action"] == "advisory_review"
    data["result"] = {"task_id": "t-0001", "artifacts": [
        {"id": "run-status", "kind": "figure", "mime": "image/svg+xml", "svg": "<svg/>"},
    ]}
    posted = []

    def fake_post(path, payload):
        posted.append((path, payload))
        if path.endswith("/review"):
            return {"ok": True, "advisory": True, "review": {"results": []}}
        return {"ok": True}

    monkeypatch.setattr(tui.cli, "api_post", fake_post)
    prompts = iter(["", "y", ""])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(prompts))
    message = tui._advisory_review(
        None, data, {"selected": 3, "detail": "review", "row": 0,
                     "filter_text": ""})
    assert posted == [("/result/t-0001/review", {"artifact_id": "run-status"})]
    assert "no decision recorded" in message
    data["advisory_review"]["decision"] = {"ok": True, "recorded": {"decision": "dismiss"}}
    text = _text(tui.render_frame(data, 120, 40, selected=3, ui=ui))
    assert "advisory run-status · decision dismiss" in text


# --------------------------------------------------------------- runs/SSE


def test_sse_reader_cookie_fallback_on_401(monkeypatch):
    from test_tui_plan import _advisory_data  # noqa: F401 - fixture module loaded

    calls = []

    class _Response:
        def __init__(self, lines):
            self._lines = iter(lines)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def readline(self):
            return next(self._lines, b"")

    monkeypatch.setattr(cli, "_loopback_session_cookie",
                        lambda force=False: "pf_console_session=cookie-token")
    def fake_urlopen(request, timeout=None):
        calls.append((request.full_url, dict(request.header_items())))
        if request.full_url.endswith("/events/t-1") and len(calls) == 1:
            raise HTTPError(request.full_url, 401, "Unauthorized", Message(), None)
        if request.full_url.endswith("/events/t-1"):
            assert dict(request.header_items()).get("Cookie") == \
                "pf_console_session=cookie-token"
            return _Response([
                b'data: {"seq": 0, "kind": "run_started", "message": "started"}\n',
                b"",
            ])
        raise AssertionError(request.full_url)

    monkeypatch.setattr(tui.urllib.request, "urlopen", fake_urlopen)
    out = tui._queue_mod.Queue(maxsize=100)
    tui._sse_reader("t-1", "http://127.0.0.1:8765/api/v3", "", out,
                    threading.Event())
    items = []
    while not out.empty():
        items.append(out.get_nowait())
    assert ("event", {"seq": 0, "kind": "run_started", "message": "started"}) in items
    assert any(kind == "ended" for kind, _ in items)
    assert len(calls) == 2
    assert "Authorization" not in calls[0][1]


def test_sse_http_errors_timeout_and_drain_fallback_preserve_run_status(monkeypatch):
    for code, expected_word in ((403, "stream unavailable"),
                                (404, "stream unavailable"),
                                (503, "stream unavailable"),
                                (401, "stream unavailable")):
        monkeypatch.setattr(cli, "_loopback_session_cookie", lambda force=False: "")
        def fake_urlopen(request, timeout=None, _code=code):
            raise HTTPError(request.full_url, _code, "err", Message(), None)
        monkeypatch.setattr(tui.urllib.request, "urlopen", fake_urlopen)
        out = tui._queue_mod.Queue(maxsize=100)
        tui._sse_reader("t-1", "http://127.0.0.1:8765/api/v3", "key", out,
                        threading.Event())
        state = {"events": [], "log_lines": [], "dropped_events": 0,
                 "last_event_seq": -1, "stream_task": "t-1",
                 "stream_queue": out,
                 "stream_state": "connecting", "stream_message": ""}
        tui._drain_stream({}, state)
        assert state["stream_state"] == expected_word, (code, state)
        assert state["stream_message"] == expected_word

    def timeout_urlopen(request, timeout=None):
        raise TimeoutError("timed out")
    monkeypatch.setattr(tui.urllib.request, "urlopen", timeout_urlopen)
    out = tui._queue_mod.Queue(maxsize=100)
    tui._sse_reader("t-1", "http://127.0.0.1:8765/api/v3", "key", out,
                    threading.Event())
    data = {"runs": {"runs": [{"task_id": "t-1", "status": "running"}]}}
    state = {"events": [], "log_lines": [], "dropped_events": 0,
             "last_event_seq": -1, "stream_task": "t-1", "stream_queue": out,
             "stream_state": "streaming", "stream_message": ""}
    tui._drain_stream(data, state)
    assert state["stream_state"] == "stream ended (read error)"
    assert state["stream_message"] == "stream ended (read error)"
    assert data["runs"]["runs"][0]["status"] == "running"


def test_sse_reconnect_dedup_and_dropped_queue_accounting():
    item = {"seq": 0, "kind": "x"}
    q = tui._queue_mod.Queue(maxsize=1)
    tui._sse_put(q, ("event", item))
    tui._sse_put(q, ("event", {"seq": 1, "kind": "y"}))
    state = {"events": [], "log_lines": [], "dropped_events": 0,
             "last_event_seq": -1, "stream_task": "t-1", "stream_queue": q}
    assert tui._drain_stream({}, state) is True
    assert state["events"] == [item]
    assert state["dropped_events"] == 1

    # Reconnect replays seq 0/1; the already-seen seq is skipped, new seq kept.
    replay = tui._queue_mod.Queue(maxsize=10)
    for event in ({"seq": 0, "kind": "a"}, {"seq": 1, "kind": "b"},
                  {"seq": 2, "kind": "c"}):
        replay.put(("event", event))
    state["stream_queue"] = replay
    state["last_event_seq"] = 1
    tui._drain_stream({}, state)
    assert [event["seq"] for event in state["events"]] == [0, 2]
    assert state["dropped_events"] == 1


def test_every_surface_inspector_keeps_typed_sections():
    data = _base_data()
    for selected in range(8):
        ui = {"selected": selected, "composer_open": selected == 1,
              "composer_mode": "swarm_convergence", "row": 0,
              "activity_tab": "trace", "quality_tab": "checks"}
        frame = _text(tui.render_frame(data, 120, 40, selected=selected, ui=ui))
        assert "─ prompt" in frame and "INSPECTOR" not in frame
        drawer = _text(tui.render_frame(
            data, 120, 50, selected=selected, ui={**ui, "drawer": True}))
        for heading in ("SCOPE", "BOUNDARY", "HEALTH", "LATEST"):
            assert heading in drawer, (selected, heading)
        assert "\x1b" not in frame


def test_drain_stream_bounds_log_ring_and_counts_drops():
    q = tui._queue_mod.Queue(maxsize=3000)
    for index in range(2050):
        q.put(("event", {"seq": index, "message": "line %d" % index}))
    state = {"events": [], "log_lines": [], "dropped_events": 0,
             "last_event_seq": -1, "stream_task": "t-1", "stream_queue": q}
    assert tui._drain_stream({}, state) is True
    assert len(state["events"]) == 2050
    assert len(state["log_lines"]) == model.LOG_RING_LIMIT
    assert state["log_lines"][0] == "line 50"
    assert state["log_lines"][-1] == "line 2049"


def test_sse_start_guard_and_stop_sets_event(monkeypatch):
    state = {"stream_state": "idle", "stream_message": "", "stream_task": ""}
    data = {"auth_error": "auth_required: missing"}
    tui.start_stream("t-1", data, state)
    assert state["stream_state"] == "stream unavailable"
    assert state.get("stream_thread") is None
    assert "auth_required" in state["stream_message"]

    started = threading.Event()
    monkeypatch.setattr(tui, "_sse_reader",
                        lambda *args: started.set())
    state2 = {"stream_state": "idle", "stream_message": ""}
    tui.start_stream("t-2", {}, state2)
    started.wait(1.0)
    assert state2["stream_task"] == "t-2"
    stop_event = state2["stream_stop"]
    tui.stop_stream(state2)
    assert stop_event.is_set()
    assert state2["stream_queue"] is None and state2["stream_task"] == ""


def test_runs_membership_loader_and_agents_tab(monkeypatch):
    data = _base_data()
    data.pop("membership", None)
    data["runs"] = {"runs": [{"task_id": "t-0001", "status": "running"}]}
    requested = []

    def fake_get(path):
        requested.append(path)
        if path.startswith("/status/"):
            return {"task_id": "t-0001", "status": "running"}
        if path.startswith("/run/"):
            return {"task_id": "t-0001", "files": {"generated": []}}
        if path.startswith("/membership/"):
            return {"task_id": "t-0001", "observed": True, "source": "membership.json",
                    "members": [{"agent_id": "opencode", "state": "active",
                                 "axis": "liveness=alive"}]}
        raise AssertionError(path)

    monkeypatch.setattr(tui.cli, "api_get", fake_get)
    tui._load_surface_details(
        data, {"selected": 4, "row": 0, "selected_run_id": "t-0001",
               "activity_tab": "trace"}, force=False)
    assert "/membership/t-0001" in requested
    assert data["membership"]["members"][0]["agent_id"] == "opencode"
    assert not any(path.startswith("/result/") for path in requested)
    text = _text(tui.render_frame(
        data, 120, 40, selected=4,
        ui={"selected": 4, "row": 0, "activity_tab": "agents"}))
    assert "MEMBERSHIP observed:yes source:membership.json members:1" in text
    assert "opencode" in text and "liveness=alive" in text
    assert "membership 1 member(s)" in text


# ------------------------------------------------------- live local server


class _TuiTestServer:
    """Ephemeral loopback HTTP server for real client/auth/SSE tests."""

    def __init__(self, cookie=True):
        self.cookie = cookie
        self.requests = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "TuiTest/1"

            def log_message(self, *_args):
                pass

            def _send_json(self, code, payload, headers=None):
                body = json.dumps(payload).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                for name, value in (headers or {}).items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(body)

            def _cookie_ok(self):
                return "pf_console_session=test-cookie" in self.headers.get("Cookie", "")

            def do_GET(self):
                from urllib.parse import urlsplit
                outer.requests.append(("GET", self.path, dict(self.headers)))
                path = urlsplit(self.path).path
                if path == "/":
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html")
                    if outer.cookie:
                        self.send_header("Set-Cookie",
                                         "pf_console_session=test-cookie; HttpOnly; SameSite=Strict")
                    self.send_header("Content-Length", "2")
                    self.end_headers()
                    self.wfile.write(b"ok")
                    return
                if path == "/api/v3/observability":
                    authorized = self.headers.get("Authorization") == "Bearer right-key"
                    if not self._cookie_ok() and not authorized:
                        self._send_json(401, {"detail": "Invalid or missing API key"})
                        return
                    self._send_json(200, {"totals": {"runs": 1, "events": 1},
                                          "jobs": [], "events": [], "flow": [],
                                          "buckets": [], "checks": []})
                    return
                if path == "/api/v3/events/t-1":
                    if not self._cookie_ok():
                        self._send_json(401, {"detail": "Invalid or missing API key"})
                        return
                    body = (b'data: {"seq": 0, "kind": "run_started", '
                            b'"message": "hello"}\n\n'
                            b'data: {"type": "heartbeat"}\n\n')
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                if path in ("/api/v3/cookie_fail",):
                    self._send_json(403, {"detail": "bad origin"})
                    return
                if path == "/api/v3/rate":
                    self._send_json(429, {"error": "queue_full"},
                                    {"Retry-After": "30"})
                    return
                if path == "/api/v3/bad_request":
                    self._send_json(422, {"detail": "task_description is required"})
                    return
                if path == "/api/v3/down":
                    self._send_json(503, {"detail": "unavailable"})
                    return
                if path.startswith("/api/v3/"):
                    self._send_json(200, {})
                    return
                self._send_json(404, {"detail": "not found"})

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0") or 0)
                body = self.rfile.read(length)
                outer.requests.append(("POST", self.path, dict(self.headers), body))
                if self.path == "/api/v3/sources/files":
                    if not self._cookie_ok():
                        self._send_json(401, {"detail": "Invalid or missing API key"})
                        return
                    self._send_json(200, {"ok": True,
                                          "files": ["part"],
                                          "contains_note": b"hello" in body})
                    return
                self._send_json(200, {"ok": True})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:%d/api/v3" % self.server.server_address[1]

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


@pytest.fixture
def tui_server(monkeypatch):
    server = _TuiTestServer(cookie=True)
    monkeypatch.setenv("ADVERGE_API_BASE", server.base)
    monkeypatch.setenv("ADVERGE_API_KEY", "")
    monkeypatch.setattr(cli, "_LOOPBACK_COOKIES", {})
    try:
        yield server
    finally:
        server.close()


def test_ephemeral_server_cookie_fallback_for_tui_fetch_and_multipart(tui_server):
    data = tui._fetch()
    assert data["error"] is None
    assert data["observability"]["totals"]["runs"] == 1
    assert any(method == "GET" and path == "/" for method, path, *_ in tui_server.requests)
    # Authorization absent; loopback cookie was used after the 401 challenge.
    obs = next(req for req in tui_server.requests
               if req[1].startswith("/api/v3/observability")
               and "pf_console_session=test-cookie" in req[2].get("Cookie", ""))
    assert "Authorization" not in obs[2]

    response = cli.api_post_multipart(
        "/sources/files", fields={},
        files=[("files", "note.txt", b"hello")])
    assert response == {"ok": True, "files": ["part"], "contains_note": True}
    posts = [req for req in tui_server.requests
             if req[0] == "POST" and req[1] == "/api/v3/sources/files"]
    assert any("pf_console_session=test-cookie" in req[2].get("Cookie", "")
               for req in posts)
    assert not any(req[2].get("Authorization") for req in posts)


def test_ephemeral_server_sse_cookie_fallback_and_error_named_states(tui_server):
    out = tui._queue_mod.Queue(maxsize=100)
    tui._sse_reader("t-1", tui_server.base, "", out, threading.Event())
    items = []
    while not out.empty():
        items.append(out.get_nowait())
    assert ("event", {"seq": 0, "kind": "run_started", "message": "hello"}) in items
    assert any(kind == "ended" for kind, _ in items)

    for path, expected in (("/cookie_fail", "forbidden"),
                           ("/rate", "queue_full"),
                           ("/bad_request", "invalid_request"),
                           ("/down", "server_error")):
        with pytest.raises(SystemExit) as excinfo:
            cli.api_get(path)
        message = model.error_message(excinfo.value)
        assert expected in message, (path, message)
    with pytest.raises(SystemExit) as excinfo:
        cli.api_get("/rate")
    assert "Retry-After 30" in model.error_message(excinfo.value)


def test_ephemeral_server_bearer_auth_and_wrong_key_cookie_fallback(tui_server):
    old_key = os.environ.get("ADVERGE_API_KEY")
    try:
        os.environ["ADVERGE_API_KEY"] = "right-key"
        data = cli.api_get("/observability")
        assert data["totals"]["runs"] == 1
        req = next(item for item in tui_server.requests
                   if item[1].startswith("/api/v3/observability")
                   and item[2].get("Authorization") == "Bearer right-key")
        assert "pf_console_session" not in req[2].get("Cookie", "")

        # A wrong bearer is rejected; the loopback cookie path still succeeds.
        tui_server.requests.clear()
        os.environ["ADVERGE_API_KEY"] = "wrong-key"
        cli._LOOPBACK_COOKIES.clear()
        data = cli.api_get("/observability")
        assert data["totals"]["runs"] == 1
        obs_requests = [item for item in tui_server.requests
                        if item[1].startswith("/api/v3/observability")]
        assert obs_requests[0][2].get("Authorization") == "Bearer wrong-key"
        assert "pf_console_session=test-cookie" in obs_requests[-1][2].get("Cookie", "")
    finally:
        if old_key is None:
            os.environ.pop("ADVERGE_API_KEY", None)
        else:
            os.environ["ADVERGE_API_KEY"] = old_key


def test_ephemeral_server_401_without_cookie_is_auth_required(monkeypatch):
    server = _TuiTestServer(cookie=False)
    monkeypatch.setenv("ADVERGE_API_BASE", server.base)
    monkeypatch.setenv("ADVERGE_API_KEY", "")
    monkeypatch.setattr(cli, "_LOOPBACK_COOKIES", {})
    try:
        with pytest.raises(SystemExit) as excinfo:
            cli.api_get("/observability")
        message = model.error_message(excinfo.value)
        assert "auth_required" in message
        assert "ADVERGE_API_KEY" in message or "key file" in message
    finally:
        server.close()


# -------------------------------------------------------- packaging launcher


def test_packaging_launcher_template_forwards_tui():
    root = Path(__file__).resolve().parents[1]
    script = (root / "scripts" / "build_deb.sh").read_text(encoding="utf-8")
    assert 'if [ "${1:-}" = "--tui" ]' in script
    assert 'exec /usr/bin/python3 -m adverge.cli tui "$@"' in script
    # Installed launcher is read-only host state; verify it when present.
    launcher = Path("/usr/bin/peerforge-adverge-coding")
    if launcher.is_file():
        text = launcher.read_text(encoding="utf-8")
        assert "--tui" in text and "adverge.cli tui" in text
        help_proc = subprocess.run(
            [str(launcher), "--tui", "--help"], capture_output=True,
            text=True, timeout=20)
        assert help_proc.returncode == 0, help_proc.stderr
        assert "adverge tui" in help_proc.stdout and "--once" in help_proc.stdout
        env = dict(os.environ, ADVERGE_API_BASE="http://127.0.0.1:59999/api/v3",
                   ADVERGE_API_KEY="", TERM="xterm-256color")
        once = subprocess.run(
            [str(launcher), "--tui", "--once", "--width", "120",
             "--height", "40"], capture_output=True, text=True, timeout=30,
            env=env)
        assert once.returncode == 0, once.stderr
        assert len(once.stdout.splitlines()) == 40
        assert "PeerForge v9.10" in once.stdout and "─ prompt" in once.stdout
        assert "\x1b" not in once.stdout


def test_cli_tui_flag_forwarding_and_workspace_env_restored(monkeypatch, tmp_path):
    calls = []
    monkeypatch.delenv("ADVERGE_WORKSPACE", raising=False)
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / ".peerforge-workspace.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(
        tui, "main",
        lambda argv: calls.append((argv, os.environ.get("ADVERGE_WORKSPACE"))) or 0)
    rc = cli.main(["tui", "--workspace", str(ws), "--interval", "2",
                   "--width", "90", "--height", "30", "--view", "providers",
                   "--once"])
    assert rc == 0
    assert len(calls) == 1
    argv, env_workspace = calls[0]
    assert argv == ["--interval", "2.0", "--width", "90", "--height", "30",
                    "--view", "providers", "--once"]
    assert env_workspace == str(ws)
    assert "ADVERGE_WORKSPACE" not in os.environ
