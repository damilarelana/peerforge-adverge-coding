"""Deterministic tests for the Ante-inspired TUI primitives integration.

Covers the vendored primitives module, readline/multiline/paste composer,
@ and / completion, permission modes + numbered approvals + previews,
session journal resume/fork/rewind/rollover with damaged records, context /
compaction panels and trim notices, fullscreen/transcript/OSC52/attention,
adaptive polling and bounded subprocess execution. No live service or user
state is touched: every test uses fixtures, fake curses screens and tmp state.
"""
from __future__ import annotations

import base64
import io
import json
import os
import sys
import time

import pytest

from adverge import cli, tui
from adverge.tui_views import model, panes, primitives, session

from test_tui_features import _FakeCurses, _FakeScreen
from test_tui_plan import _base_data


# ------------------------------------------------------------------ helpers


class _TtyStream(io.StringIO):
    def __init__(self, tty: bool = True):
        super().__init__()
        self._tty = tty

    def isatty(self) -> bool:
        return self._tty


def _decode_osc52(escape: str) -> str:
    assert escape.startswith("\x1b]52;c;") and escape.endswith("\x07")
    return base64.b64decode(escape[7:-1]).decode("utf-8")


# ------------------------------------------------------------ vendored core


def test_vendored_primitives_are_stdlib_and_cell_safe():
    assert primitives.display_width("界a") == 3
    clipped = primitives.clip_cells("ab界cd", 4)
    assert primitives.display_width(clipped) <= 4
    wrapped = primitives.wrap_cells("abc\ndef", 2)
    assert wrapped == ["ab", "c", "de", "f"]


# ----------------------------------------------------------------- composer


def test_composer_readline_history_undo_multiline_and_paste_expand():
    state = {"selected": 1, "composer_open": True,
             "composer_text": "one two", "composer_focus": "task",
             "composer_mode": "swarm_convergence"}
    # Ctrl-W kill word, Ctrl-Y yank, Ctrl-A/E, Alt-B/F word movement.
    model.update_state_for_key(state, "CTRL_W", {})
    assert state["composer_text"] == "one "
    model.update_state_for_key(state, "CTRL_Y", {})
    assert state["composer_text"] == "one two"
    model.update_state_for_key(state, "CTRL_A", {})
    assert state.get("composer_cursor") == 0
    model.update_state_for_key(state, "ALT_F", {})
    assert state.get("composer_cursor") == 3
    model.update_state_for_key(state, "ALT_B", {})
    assert state.get("composer_cursor") == 0
    model.update_state_for_key(state, "x", {})
    assert state["composer_text"] == "xone two"
    model.update_state_for_key(state, "CTRL_Z", {})
    assert state["composer_text"] == "one two"
    model.update_state_for_key(state, "ALT_Z", {})
    assert state["composer_text"] == "xone two"
    # Ctrl-U kill to start, Ctrl-K kill to end.
    model.update_state_for_key(state, "CTRL_E", {})
    model.update_state_for_key(state, "CTRL_U", {})
    assert state["composer_text"] == ""
    model.update_state_for_key(state, "CTRL_Y", {})
    assert state["composer_text"] == "xone two"
    model.update_state_for_key(state, "CTRL_A", {})
    model.update_state_for_key(state, "CTRL_K", {})
    assert state["composer_text"] == ""

    # Multiline via Shift-Enter / Ctrl-J string keys, plan and submit.
    model.update_state_for_key(state, "SHIFT_ENTER", {})
    model.update_state_for_key(state, "x", {})
    model.update_state_for_key(state, "CTRL_J", {})
    model.update_state_for_key(state, "y", {})
    assert state["composer_text"] == "\nx\ny"
    model.update_state_for_key(state, 10, {})
    assert state["composer_confirm"] is True
    model.update_state_for_key(state, 10, {})
    assert "\nx\ny" in state["composer_history"]
    assert state["composer_confirm"] is False

    # History recall: Up restores the submitted task, Down restores the draft.
    state2 = {"selected": 1, "composer_open": True, "composer_text": "draft",
              "composer_history": list(state["composer_history"]),
              "composer_mode": "swarm_convergence", "composer_focus": "task"}
    model.update_state_for_key(state2, "UP", {})
    assert state2["composer_text"] == "\nx\ny"
    model.update_state_for_key(state2, "DOWN", {})
    assert state2["composer_text"] == "draft"

    # Large paste collapses to a token; Ctrl-T expands/collapses on submit.
    pasted = "\x1b[200~line1\nline2\nline3\nline4\nline5\x1b[201~"
    action = model.update_state_for_key(state2, pasted, {})
    assert action["action"] == "ignore"
    assert state2["composer_text"] == "draft[Pasted text #1 +4 lines]"
    assert model.composer_visible_text(state2) == "draft[Pasted text #1 +4 lines]"
    model.update_state_for_key(state2, "CTRL_T", {})
    assert "line1\nline2" in model.composer_visible_text(state2)
    model.update_state_for_key(state2, "CTRL_T", {})
    assert model.composer_visible_text(state2) == "draft[Pasted text #1 +4 lines]"
    model.update_state_for_key(state2, 10, {})
    assert state2["composer_confirm"] is True
    model.update_state_for_key(state2, 10, {})
    assert "line5" in state2["composer_text"]
    assert any("line5" in entry for entry in state2["composer_history"])


def test_at_completion_renders_and_inserts_candidate():
    data = _base_data()
    state = {"selected": 1, "composer_open": True, "composer_text": "inspect ",
             "composer_mode": "swarm_convergence", "composer_focus": "task"}
    action = model.update_state_for_key(state, "@", data)
    assert action["action"] == "ignore"
    assert state["overlay"] == "completion"
    assert state["composer_text"] == "inspect @"
    for ch in "source:":
        model.update_state_for_key(state, ch, data)
    assert state["completion_query"] == "source:"
    matches = model.composer_completions(data, "source:")
    assert "@source:src-1" in matches
    frame = "\n".join(tui.render_frame(
        data, 120, 40, selected=1,
        ui={"selected": 1, "composer_open": True, "overlay": "completion",
            "completion_query": "source:", "completion_index": 0}))
    assert "COMPLETE @" in frame and "@source:src-1" in frame
    enter = model.update_state_for_key(state, 10, data)
    assert enter["action"] == "ignore"
    assert state["overlay"] == ""
    assert state["composer_text"] == "inspect @source:src-1"
    assert "Completion inserted" in state["message"]


def test_slash_command_path_and_palette_actions():
    data = _base_data()
    state = {"selected": 1, "composer_open": True, "composer_text": "",
             "composer_mode": "swarm_convergence", "composer_focus": "task"}
    action = model.update_state_for_key(state, "/", data)
    assert action["action"] == "open_palette"
    assert state["overlay"] == "palette" and state["palette_query"] == "/"
    for ch in "context":
        model.update_state_for_key(state, ch, data)
    assert state["palette_query"] == "/context"
    enter = model.update_state_for_key(state, 10, data)
    assert enter["action"] == "open_context"
    assert state["overlay"] == "context"
    labels = [label for label, _ in model.palette_rows("/")]
    for needle in ("/context", "/session replay", "/session fork",
                   "/session rewind", "/session clear", "/transcript",
                   "/copy", "/copy-run"):
        assert any(needle in label for label in labels), needle
    fork_state = {"selected": 0, "overlay": "palette",
                  "palette_query": "/session fork", "palette_index": 0}
    fork_action = model.update_state_for_key(fork_state, 10, data)
    assert fork_action["action"] == "session_fork"
    assert fork_state["overlay"] == ""


# --------------------------------------------------------- permissions / approval


def test_permission_modes_cycle_visible_and_destructive_labels():
    state = {}
    assert model.permission_mode(state) == "confirm"
    model.update_state_for_key(state, ord("m"), {})
    assert state["permission_mode"] == "auto_safe"
    model.update_state_for_key(state, ord("m"), {})
    assert state["permission_mode"] == "read_only"
    model.update_state_for_key(state, ord("m"), {})
    assert state["permission_mode"] == "confirm"

    data = _base_data()
    frame = "\n".join(tui.render_frame(
        data, 120, 40, ui={"permission_mode": "auto_safe"}))
    assert "perm: auto_safe" in frame
    narrow = panes.bottom_strip(data, 80, {"permission_mode": "auto_safe"})
    assert "perm: auto_safe" in narrow and "conn:" in narrow
    context_panel = "\n".join(panes.context_lines(
        data, 120, 40, {"permission_mode": "read_only", "attention": True}))
    assert "permission     read_only" in context_panel
    help_text = "\n".join(panes.help_lines(120, 40))
    assert "read_only" in help_text and "auto_safe" in help_text

    labels = primitives.approval_labels("delete source", destructive=True)
    assert labels[2]["id"] != "allow_always"
    assert "cannot be always allowed" in labels[2]["label"]
    snapshot = model.approval_snapshot(
        "delete source src-1", "api_key=supersecret", destructive=True)
    assert "supersecret" not in snapshot["preview"]
    assert "[redacted]" in snapshot["preview"]
    assert snapshot["choices"][2]["id"] != "allow_always"
    rendered = "\n".join(panes.approval_lines(snapshot, 120, 40))
    assert "APPROVAL REQUIRED" in rendered
    assert "1. Yes" in rendered
    assert "cannot be always allowed" in rendered
    assert "supersecret" not in rendered


def test_approval_overlay_keys_tab_preview_and_feedback():
    snapshot = model.approval_snapshot(
        "delete source src-1", "Bearer supersecret123", destructive=True)
    state = {"overlay": "approval", "approval": snapshot}
    model.update_state_for_key(state, 9, {})  # Tab preview
    assert state["approval"]["preview_visible"] is True
    prompt = model.approval_prompt_from_state(state)
    rendered = "\n".join(panes.approval_lines(prompt, 120, 40))
    assert "[redacted]" in rendered and "supersecret123" not in rendered
    assert "shown below (redacted)" in rendered
    # Choose option 5 (deny with feedback) -> type feedback -> Enter.
    model.update_state_for_key(state, ord("5"), {})
    assert state["approval"]["feedback_mode"] is True
    for ch in "do not delete":
        model.update_state_for_key(state, ch, {})
    assert state["approval"]["feedback"] == "do not delete"
    decision = model.update_state_for_key(state, 10, {})
    assert decision["action"] == "approval_decision"
    assert decision["choice"] == "deny_feedback"
    assert decision["reason"]
    # Esc from an approval denies without writing.
    state2 = {"overlay": "approval", "approval": snapshot}
    deny = model.update_state_for_key(state2, 27, {})
    assert deny == {"action": "approval_decision", "choice": "deny", "reason": ""}


def test_interactive_approval_prompt_tab_numbered_and_destructive(monkeypatch):
    screen = _FakeScreen(keys=[9, ord("1")])
    choice, reason = tui._approval_prompt(
        screen, "delete source src-1", "api_key=supersecret", True)
    assert (choice, reason) == ("allow_once", "")
    frames = "\n".join(screen.frames)
    assert "APPROVAL REQUIRED" in frames
    assert "cannot be always allowed" in frames
    assert "supersecret" not in frames and "[redacted]" in frames
    # Option 3 is blocked for destructive actions (maps to deny, never always).
    screen2 = _FakeScreen(keys=[ord("3")])
    choice2, _reason2 = tui._approval_prompt(
        screen2, "delete source src-1", "preview", True)
    assert choice2 in ("deny", "deny_destructive")
    # Non-destructive option 2 allows for this session.
    screen3 = _FakeScreen(keys=[ord("2")])
    choice3, _ = tui._approval_prompt(screen3, "set cost budget", "usd=5", False)
    assert choice3 == "allow_session"
    # Esc denies.
    screen4 = _FakeScreen(keys=[27])
    choice4, _ = tui._approval_prompt(screen4, "set cost budget", "", False)
    assert choice4 == "deny"


def test_permission_gate_numbered_choices_session_always_feedback_and_redaction(monkeypatch):
    data = _base_data()
    deleted = []
    monkeypatch.setattr(tui.cli, "api_delete",
                        lambda path: deleted.append(path) or {"ok": True})
    posted = []
    monkeypatch.setattr(tui.cli, "api_post",
                        lambda path, payload: posted.append((path, payload)) or {"usd": 1.0})

    # read_only denies without prompting or calling the API.
    def fail_prompt(*_a, **_k):
        raise AssertionError("read_only must not prompt")
    monkeypatch.setattr(tui, "_prompt", fail_prompt)
    denied = tui._source_delete(
        None, data, {"row": 0, "permission_mode": "read_only"})
    assert "denied" in denied and "read_only" in denied and not deleted
    assert "denied" in tui._submit_run(
        data, {"composer_text": "x", "composer_mode": "swarm_convergence",
               "permission_mode": "read_only"})
    assert "denied" in tui._review_decision(
        None, data, {"row": 0, "permission_mode": "read_only"}) and not posted
    assert "denied" in tui._provider_delete(
        None, "qa-gateway", {"permission_mode": "read_only"}) and not deleted

    # Destructive actions stay ask-only under auto_safe (never auto-allowed).
    answers = iter(["4"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    state = {"row": 0, "permission_mode": "auto_safe"}
    message = tui._source_delete(None, data, state)
    assert "cancelled" in message and not deleted

    # Non-destructive writes auto-allow under auto_safe without an approval prompt.
    answers = iter(["New note", "body text"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    monkeypatch.setattr(tui.cli, "api_post",
                        lambda path, payload: posted.append((path, payload)) or {
                            "id": "src-new", "status": "curated"})
    state_auto = {"row": 0, "permission_mode": "auto_safe"}
    message = tui._source_add(None, data, state_auto)
    assert "src-new" in message
    assert posted and posted[-1][0] == "/sources/text"

    # Option 1 allow once; option 2 allow session; option 3 destructive blocked.
    answers = iter(["1"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    confirm_state = {"row": 0, "permission_mode": "confirm"}
    assert "deleted" in tui._source_delete(None, data, confirm_state)
    assert deleted == ["/sources/src-1"]
    answers = iter(["2"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    assert "deleted" in tui._source_delete(None, data, confirm_state)
    assert len(deleted) == 2
    state_grants = dict(confirm_state)
    monkeypatch.setattr(tui, "_prompt", fail_prompt)
    assert "deleted" in tui._source_delete(None, data, state_grants)
    assert len(deleted) == 3

    # Destructive always (option 3) is refused and not persisted.
    answers = iter(["3"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    blocked = tui._source_delete(None, data, {"row": 0, "permission_mode": "confirm"})
    assert "cannot be always allowed" in blocked
    assert len(deleted) == 3
    assert not any("delete source" in grant
                   for grant in session.load_always_grants())

    # Non-destructive always allow persists to the state root and skips later prompts.
    answers = iter(["5.0", "3"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    budget_posts = []
    monkeypatch.setattr(tui.cli, "api_post",
                        lambda path, payload: budget_posts.append((path, payload)) or {"usd": 5.0})
    message = tui._edit_budget(None, data, {"permission_mode": "confirm"})
    assert "saved" in message and budget_posts
    grants = session.load_always_grants()
    assert "set_cost_budget" in grants
    # A fresh state still prompts for the amount, but the approval is skipped.
    fresh_state = {"permission_mode": "confirm"}
    prompts_seen = []
    answers = iter(["6.0"])

    def fresh_prompt(stdscr, label, **kwargs):
        prompts_seen.append(label)
        return next(answers)
    monkeypatch.setattr(tui, "_prompt", fresh_prompt)
    message = tui._edit_budget(None, data, fresh_state)
    assert "saved" in message
    assert len(prompts_seen) == 1  # amount input only; always grant skipped approval
    assert len(budget_posts) == 2

    # Reject with feedback never writes and records the feedback.
    feedback_state = {"permission_mode": "confirm",
                      "permission_always_grants": []}
    answers = iter(["7.0", "5", "do not raise it"])
    monkeypatch.setattr(tui, "_prompt", lambda *a, **k: next(answers))
    before = len(budget_posts)
    message = tui._edit_budget(None, data, feedback_state)
    assert "denied with feedback" in message and "do not raise it" in message
    assert len(budget_posts) == before
    assert feedback_state["last_denial_feedback"] == "do not raise it"

    # Previews shown to prompts are redacted.
    prompts = []
    monkeypatch.setattr(tui, "_prompt",
                        lambda *a, **k: prompts.append(a[1]) or "4")
    ok, refusal = tui._approve(
        None, {"permission_mode": "confirm"}, "delete source",
        "Authorization: Bearer supersecret123 api_key=topsecret", destructive=True)
    assert not ok
    assert prompts and "supersecret123" not in prompts[0]
    assert "topsecret" not in prompts[0] and "[redacted]" in prompts[0]

    # Provider writes honor read_only while typed confirm asks (state supplied).
    monkeypatch.setattr(tui, "_prompt",
                        lambda *a, **k: "rec-1" if "id" in a[1] else "y")
    assert "denied" in tui._provider_key(
        None, "rec-1", {"permission_mode": "read_only"})


def test_run_state_permission_cycle_and_session_journal_roundtrip(monkeypatch):
    data = _base_data()
    monkeypatch.setattr(tui, "_fetch", lambda: data)
    screen = _FakeScreen(keys=[ord("m"), ord("q")], size=(30, 120))
    fake = _FakeCurses(screen)
    monkeypatch.setitem(sys.modules, "curses", fake)
    assert tui.run(interval=5.0) == 0
    latest = session.TuiSession.latest()
    assert latest is not None
    events, _damaged = latest.replay()
    assert any(row.get("kind") == "permission_mode"
               and row.get("mode") == "auto_safe" for row in events)
    saved = latest.load_state()
    assert saved.get("permission_mode") == "auto_safe"


# ------------------------------------------------------------- session lifecycle


def test_session_state_restores_selected_run_and_topology(tmp_path, monkeypatch):
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "state"))
    session.TuiSession.create(session_id="resume-state").save_state({
        "selected_run_id": "run-1",
        "selected_run_status": "running",
        "composer_topology": "parallel_paths",
    })
    resumed, state, events, damaged = session.TuiSession.resume_or_create()
    assert resumed.session_id == "resume-state"
    assert damaged == 0
    assert state["selected_run_id"] == "run-1"
    assert state["selected_run_status"] == "running"
    assert state["composer_topology"] == "parallel_paths"


def test_session_journal_resume_damage_fork_rewind_rollover(tmp_path, monkeypatch):
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "state"))
    created = session.TuiSession.create(session_id="s1")
    assert str(created.directory).startswith(str(tmp_path / "state"))
    created.append("preview", preview="api_key=topsecret Bearer tok123",
                   api_key="rawsecret", nested={"password": "pw"})
    raw = created.events_path.read_text(encoding="utf-8")
    assert "topsecret" not in raw and "tok123" not in raw
    assert "rawsecret" not in raw and "pw" not in raw
    assert "[redacted]" in raw

    # Save state atomically; secret keys dropped, history redacted.
    created.save_state({"permission_mode": "auto_safe",
                        "composer_history": ["api_key=topsecret", "fix bug"],
                        "secret": "drop-me", "_editor": object()})
    saved = created.load_state()
    assert saved["permission_mode"] == "auto_safe"
    assert "drop-me" not in json.dumps(saved)
    assert "topsecret" not in json.dumps(saved)
    assert saved["composer_history"][1] == "fix bug"
    assert "_editor" not in saved

    # A damaged journal line is skipped and counted on replay/resume.
    with created.events_path.open("a", encoding="utf-8") as handle:
        handle.write("{not json}\n")
    events, damaged = created.replay()
    assert damaged == 1 and len(events) == 1
    resumed, state, replay_events, replay_damaged = \
        session.TuiSession.resume_or_create()
    assert resumed.session_id == "s1"
    assert replay_damaged == 1 and len(replay_events) == 1
    assert state["permission_mode"] == "auto_safe"

    # Fork copies events/state into a separate session directory.
    forked = created.fork("s1-fork")
    fork_events, fork_damaged = forked.replay()
    assert forked.directory != created.directory
    assert fork_damaged == 1 and len(fork_events) == 1
    assert forked.load_state()["forked_from"] == "s1"

    # Rewind drops the newest event and reports counts.
    forked.rewind(drop_last=0)
    forked.append("first", x=1)
    forked.append("second", x=2)
    result = forked.rewind(drop_last=1)
    remaining, _ = forked.replay()
    assert result["removed"] == 1
    assert [row["kind"] for row in remaining][-1] == "first"

    # Rollover archives the old journal and empties the live one.
    archived = forked.rollover()
    assert archived["archived"] and os.path.exists(archived["archived"])
    assert forked.replay()[0] == []
    forked.append("third", x=3)
    cleared = forked.clear()
    assert cleared["events"] == 1
    assert forked.replay()[0] == []

    # Bounded journal: rewrites to the newest MAX_JOURNAL_EVENTS when over cap.
    fresh = session.TuiSession.create(session_id="bounded")
    monkeypatch.setattr(session, "MAX_JOURNAL_BYTES", 200)
    monkeypatch.setattr(session, "MAX_JOURNAL_EVENTS", 2)
    for index in range(6):
        fresh.append("e", index=index, note="x" * 80)
    assert len(fresh.replay()[0]) <= 2


def test_session_commands_through_tui_helpers_and_no_task_mutation(tmp_path, monkeypatch):
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "state"))
    data = _base_data()
    before = json.dumps(data, sort_keys=True)
    sess = session.TuiSession.create(session_id="live")
    sess.append("action", action="surface")
    sess.save_state({"permission_mode": "auto_safe",
                     "composer_history": ["old task"]})
    with sess.events_path.open("a", encoding="utf-8") as handle:
        handle.write("broken-line\n")
    runtime = {"session": sess}
    ui = {"selected": 0, "permission_mode": "confirm"}
    message = tui._session_command("session_replay", runtime, ui)
    assert "damaged" in message and "1" in message
    assert ui["permission_mode"] == "auto_safe"
    assert ui["composer_history"] == ["old task"]
    assert ui["session_damaged"] == 1

    old_id = sess.session_id
    message = tui._session_command("session_fork", runtime, ui)
    assert runtime["session"].session_id != old_id
    assert "Forked session" in message
    assert ui["session_id"] == runtime["session"].session_id

    runtime["session"].append("a", n=1)
    runtime["session"].append("b", n=2)
    count_before = len(runtime["session"].replay()[0])
    message = tui._session_command("session_rewind", runtime, ui)
    assert "removed 1" in message
    assert len(runtime["session"].replay()[0]) == count_before - 1

    message = tui._session_command("session_clear", runtime, ui)
    assert "rolled over" in message
    assert runtime["session"].replay()[0] == []
    assert json.dumps(data, sort_keys=True) == before


# --------------------------------------------------- context / compaction UX


def test_context_summary_grid_trim_and_compaction_notice():
    assert primitives.context_summary(None, None)["state"] == "unknown"
    assert primitives.context_summary(10, 0)["state"] == "unknown"
    unknown_grid = primitives.context_grid(None, None, width=16, height=2)
    assert unknown_grid == ["context: unknown", "context: unknown"]
    known = primitives.context_summary(9000, 10000)
    assert known["state"] == "compact" and known["percent"] == 90.0
    assert primitives.context_summary(11000, 10000)["state"] == "overflow"
    grid = primitives.context_grid(9000, 10000, width=20, height=2)
    assert any("█" in row for row in grid)
    text, trimmed, removed = primitives.trim_preserving_edges(
        "HEAD-" + ("x" * 1000) + "-TAIL", 120, head_ratio=0.3)
    assert trimmed and removed > 900
    assert text.startswith("HEAD-") and text.endswith("-TAIL")
    assert "[trimmed" in text
    notice = primitives.compaction_notice(9000, 10000, trimmed_chars=55)
    assert "compaction summary written" in notice and "trimmed 55" in notice
    assert primitives.compaction_notice(None, None) == "context: unknown"


def test_context_panel_unknown_and_known_plus_trim_notice():
    data = _base_data()
    unknown = "\n".join(panes.context_lines(
        data, 120, 40, {"session_id": "s1", "session_events": 2,
                        "session_damaged": 1}))
    assert "CONTEXT · COMPACTION" in unknown
    assert "context_field enabled" in unknown
    assert "no token usage reported; never 0" in unknown
    assert "context: unknown" in unknown
    assert "compaction     context: unknown" in unknown
    assert "session        s1 · events 2 · damaged 1" in unknown

    data["run_status"] = {"task_id": "t-0001", "status": "running",
                          "context_used": 9000, "context_limit": 10000}
    known = "\n".join(panes.context_lines(
        data, 120, 40, {"trimmed_chars": 42}))
    assert "9000 / 10000 tokens (90.0%)" in known
    assert "state compact" in known
    assert "█" in known
    assert "compaction summary written" in known
    assert "trimmed        42 chars" in known

    # /context overlay through render_frame is width bounded and ANSI-free.
    lines = tui.render_frame(data, 120, 40, ui={"overlay": "context"})
    assert len(lines) == 40 and all(len(line) == 120 for line in lines)
    text = "\n".join(lines)
    assert "CONTEXT · COMPACTION" in text and "\x1b" not in text

    # Stream trimming records trimmed_chars and a compaction notice.
    state = {"events": [], "log_lines": [], "dropped_events": 0}
    queue = tui._queue_mod.Queue()
    queue.put_nowait(("event", {"seq": 0, "kind": "phase",
                                "message": "A" * 6000 + "TAIL"}))
    state["stream_queue"] = queue
    assert tui._drain_stream(data, state) is True
    assert state["trimmed_chars"] > 0
    assert "[trimmed" in state["log_lines"][0]
    assert state["log_lines"][0].endswith("TAIL")
    work = "\n".join(tui.render_frame(
        data, 120, 40, selected=1,
        ui={"selected": 1, "composer_open": True,
            "composer_mode": "swarm_convergence",
            "trimmed_chars": state["trimmed_chars"]}))
    assert "COMPACT" in work and "compaction summary written" in work


def test_transcript_overlay_scroll_trim_copy_and_fullscreen():
    data = _base_data()
    long_state = {"events": [{"seq": 1, "kind": "phase",
                              "message": "hello transcript"}],
                  "log_lines": ["raw log line", "X" * 50000],
                  "stream_state": "streaming", "stream_message": "live",
                  "transcript_scroll": 0}
    text, removed = model.transcript_text(data, long_state)
    assert removed > 40000
    assert "hello transcript" in text and text.endswith("XXX")
    frame = "\n".join(tui.render_frame(
        data, 120, 40, ui={"overlay": "transcript", **long_state}))
    assert "TRANSCRIPT · DETAIL" in frame
    assert "TRIM  trimmed" in frame
    assert "COPY" not in frame  # copy key is in footer/help, not a button

    # Ctrl-O toggles; j/k/PgUp/PgDn/g/G scroll; y copies; Esc closes.
    state = {}
    action = model.update_state_for_key(state, 15, data)  # Ctrl-O
    assert action["action"] == "toggle_transcript"
    assert state["overlay"] == "transcript"
    model.update_state_for_key(state, ord("k"), data)
    assert state["transcript_scroll"] == 1
    model.update_state_for_key(state, 339, data)  # PgUp
    assert state["transcript_scroll"] == 11
    model.update_state_for_key(state, 338, data)  # PgDn clamps to 1
    assert state["transcript_scroll"] == 1
    model.update_state_for_key(state, ord("g"), data)
    assert state["transcript_scroll"] > 1
    model.update_state_for_key(state, ord("G"), data)
    assert state["transcript_scroll"] == 0
    copy_action = model.update_state_for_key(state, ord("y"), data)
    assert copy_action["action"] == "copy_transcript"
    model.update_state_for_key(state, 15, data)
    assert state["overlay"] == ""

    # OSC52 copy of transcript redacts secrets; selected run copy works.
    buf = io.StringIO()
    copy_state = {"events": [{"seq": 1, "kind": "phase",
                              "message": "Authorization: Bearer supersecret123"}]}
    message = tui._copy_transcript(data, copy_state, stream=buf)
    escape = buf.getvalue()
    decoded = _decode_osc52(escape)
    assert "Copied transcript via OSC52" in message
    assert "supersecret123" not in decoded and "[redacted]" in decoded
    run_buf = io.StringIO()
    message = tui._copy_selected(data, {"selected_run_id": "t-0001"},
                                 stream=run_buf)
    assert "t-0001" in _decode_osc52(run_buf.getvalue())
    assert "Copied run id t-0001" in message

    # Fullscreen layout: rail/inspector hidden, strips kept, exact width.
    normal = tui.render_frame(data, 120, 40, selected=5,
                              ui={"selected": 5, "quality_tab": "checks"})
    assert "─ prompt" in "\n".join(normal)
    assert "│" not in "\n".join(normal)
    full = tui.render_frame(data, 120, 40, selected=5,
                            ui={"selected": 5, "quality_tab": "checks",
                                "fullscreen": True})
    assert len(full) == 40 and all(len(line) == 120 for line in full)
    full_text = "\n".join(full)
    assert "─ prompt" in full_text
    assert "QUALITY · CHECKS" in full_text
    assert "FULLSCREEN" in full_text
    assert "conn:" in full_text
    # Toggle key + alternate-screen only on a TTY.
    fs_state = {}
    assert model.update_state_for_key(fs_state, ord("F"), data)["fullscreen"] is True
    assert fs_state["fullscreen"] is True
    tty = _TtyStream(True)
    assert tui._set_fullscreen_screen(True, stream=tty) is True
    assert tty.getvalue() == "\x1b[?1049h"
    assert tui._set_fullscreen_screen(False, stream=tty) is True
    assert tty.getvalue().endswith("\x1b[?1049l")
    assert tui._set_fullscreen_screen(True, stream=_TtyStream(False)) is False


def test_attention_cues_are_opt_in_and_palette_toggle():
    state = {}
    assert model.update_state_for_key(
        state, ord("?"), _base_data())["action"] == "open_help"
    state = {}
    action = model.update_state_for_key(state, ord(":"), _base_data())
    assert action["action"] == "open_palette"
    for ch in "attention":
        model.update_state_for_key(state, ch, _base_data())
    action = model.update_state_for_key(state, 10, _base_data())
    assert action["action"] == "toggle_attention"
    assert state["attention"] is True

    buf = io.StringIO()
    assert tui._emit_attention({}, "done", "done", stream=buf) == ""
    assert buf.getvalue() == ""
    cues = tui._emit_attention({"attention": True}, "done",
                               "Run t-1 completed", stream=buf)
    assert cues.startswith("\a")
    assert "\x1b]9;PeerForge: Run t-1 completed\x07" in cues
    assert "\x1b]7501;done\x07" in cues
    assert buf.getvalue() == cues
def test_once_plain_snapshot_with_new_flags(monkeypatch, capsys):
    data = _base_data()
    monkeypatch.setattr(tui, "_fetch", lambda: data)
    assert tui.main(["--once", "--fullscreen", "--attention",
                     "--width", "120", "--height", "30"]) == 0
    out = capsys.readouterr().out
    assert "\x1b" not in out and "\a" not in out
    assert "OBSERVABILITY" in out


def test_fake_curses_bracket_paste_and_resize_esc_precedence(monkeypatch):
    data = _base_data()
    monkeypatch.setattr(tui, "_fetch", lambda: data)
    pasted = "line1\nline2\nline3\nline4\nline5"
    keys = [ord("2"), 27, ord("["), ord("2"), ord("0"), ord("0"), ord("~")]
    keys += [ord(ch) for ch in pasted]
    keys += [27, ord("["), ord("2"), ord("0"), ord("1"), ord("~")]
    keys += [27, ord("q")]
    screen = _FakeScreen(keys=keys, size=(30, 120))
    fake = _FakeCurses(screen)
    monkeypatch.setitem(sys.modules, "curses", fake)
    assert tui.run(interval=5.0) == 0
    frames = "\n".join(screen.frames)
    assert "Pasted" in frames
    assert "Pasted text #1" in frames or "collapsed block" in frames


def test_adaptive_poll_interval_and_bounded_subprocess():
    assert model.adaptive_poll_interval(5.0, active=True) == pytest.approx(2.0)
    assert model.adaptive_poll_interval(10.0, active=False) == pytest.approx(10.0)
    backed_off = model.adaptive_poll_interval(5.0, active=False, error_count=3)
    assert backed_off > 5.0
    assert primitives.adaptive_interval(False, idle_s=10.0, error_count=100,
                                        max_s=60.0) == pytest.approx(60.0)

    result = primitives.run_bounded(
        [sys.executable, "-c", "print('x' * 500)"], timeout=10.0,
        max_output_bytes=40)
    assert result.returncode == 0
    assert result.truncated is True
    assert len(result.stdout) <= 40
    assert result.duration_ms >= 0
    timed = primitives.run_bounded(
        [sys.executable, "-c", "import time; time.sleep(5)"], timeout=0.2)
    assert timed.timed_out is True


# ---------------------------------------------------------- render/debounce


def test_debounced_renderer_batches_and_forces_key_or_size_changes():
    renderer = primitives.DebouncedRenderer(min_interval=0.1)
    renderer.mark_dirty()
    assert renderer.due(now=1.0, key=(80, 24)) is True
    assert renderer.due(now=1.01, key=(80, 24)) is False
    assert renderer.due(now=1.02, key=(100, 40)) is True
    assert renderer.due(now=1.03, key=(100, 40)) is False
    assert renderer.due(now=1.03, key=(100, 40), force=True) is True
    renderer.mark_dirty()
    assert renderer.due(now=1.04, key=(100, 40)) is True


def test_prompt_mode_typing_switches_to_work_and_keeps_palette_quit():
    data = _base_data()
    state = {"selected": 0, "composer_open": True, "prompt_mode": True,
             "composer_text": "", "composer_focus": "task"}
    action = model.key_action("a", state)
    assert action["action"] == "prompt_start"
    model.update_state_for_key(state, "a", data)
    assert state["selected"] == 1 and state["composer_text"] == "a"
    assert state["composer_open"] is True
    slash = model.key_action("/", {"selected": 0, "prompt_mode": True,
                                   "composer_text": ""})
    assert slash["action"] == "open_palette" and slash["query"] == "/"
    assert model.key_action(3, {"selected": 0, "prompt_mode": True})["action"] == "quit"
