#!/usr/bin/env python3
"""PeerForge Adverge - terminal console over the shared local API.
The console is another rendering of the same facts the web/native shell and
the CLI read: ``GET /api/v3/observability``. It does not own a write, a
confirmation, or a status grammar of its own. The native shell is
transcript-first with a persistent bottom prompt, compact header/footer and
on-demand focused views/details rather than a permanent three-pane layout.
Keys:
``/`` commands, ``:`` palette, ``?`` help, ``i`` details drawer
Legacy 1..8 surface shortcuts remain available.
    c          on Sources, open the read-only sanitation check; c again closes
    p          open or close the provider routing view
    r          refresh now
    q          quit

``--once`` renders one frame to stdout (useful for a pipe or a smoke test).
The sanitation view is read-only like the console's own projection: it calls
the read-only route and never offers an apply, because a task input has no
trash and deleting a task is its retention.
"""
from __future__ import annotations

import argparse
import http.client
import ipaddress
import json
import os
import queue as _queue_mod
import re
import signal
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

from . import cli
from .tui_views import model as tui_model
from .tui_views import panes as tui_panes
from .tui_views import primitives
from .tui_views import session as tui_session
from .tui_views.prompt_shell import render_shell

SURFACES = [
    ("01", "Overview", "state · runs · next"),
    ("02", "Work", "compose · run · ledger"),
    ("03", "Sources", "library · add"),
    ("04", "Review", "queue · history"),
    ("05", "Runs", "all · graph · travel"),
    ("06", "Quality", "invariants · checks"),
    ("07", "Cost", "spend · budget"),
    ("08", "Settings", "appearance · providers"),
]
RAIL = 28
INSPECTOR = 34
DEFAULT_SUBS = ["home", "swarm_convergence", "library", "queue", "all",
                "invariants", "today", "appearance"]
MIN_FOCUS = 40
#: The rail row whose action opens the sanitation view.
SANITIZE_SURFACE = 2
#: The sanitation report's default policy, the same default the CLI and the
#: web console use for this report.
SANITIZE_POLICY = "keep_newest"
#: Below these cells interactive mode prints a resize warning instead of lying.
MIN_TERMINAL_WIDTH = tui_model.MIN_WIDTH
MIN_TERMINAL_HEIGHT = tui_model.MIN_HEIGHT
#: Request budget: 10 s default CLI timeout; the SSE read is explicit.
SSE_READ_TIMEOUT = 35
#: The server's own per-file upload cap; checked before reading into memory.
SOURCE_FILE_MAX_BYTES = 10 * 1024 * 1024


def _approval_key(label: str) -> str:
    text = re.sub(r"[^a-z0-9]+", "_", str(label or "").strip().lower()).strip("_")
    return text[:80] or "action"


def _permission_manager_for(state: Optional[Dict[str, Any]]):
    target = state if isinstance(state, dict) else {}
    if isinstance(state, dict) and "permission_always_grants" not in state:
        state["permission_always_grants"] = tui_session.load_always_grants()

    def save_always(action: str) -> None:
        grants = tui_session.save_always_grant(action)
        if isinstance(state, dict):
            state["permission_always_grants"] = grants

    return tui_model.permission_manager(target, save_always=save_always)


def _approval_prompt_via_prompt(stdscr: Any, label: str, preview: str,
                                destructive: bool) -> Tuple[str, str]:
    """Fallback numbered prompt through ``_prompt`` (used by tests/unit calls)."""
    safe_preview = primitives.redact_preview(str(preview or ""))
    labels = primitives.approval_labels(label, destructive=destructive)
    hint = "1 yes / 2 session / 3 always%s / 4 no / 5 no+feedback" % (
        " (blocked: destructive)" if destructive else "")
    preview_text = (" | preview: " + safe_preview[:200]) if safe_preview else ""
    answer = str(_prompt(stdscr, "Approve %s? [%s]%s: " % (
        label, hint, preview_text)) or "").strip().lower()
    by_key = {str(item.get("key")): item.get("id") for item in labels}
    if answer in ("", "n", "no", "4"):
        return "deny", ""
    if answer in ("y", "yes", "allow", "1"):
        return str(by_key.get("1") or "allow_once"), ""
    if answer in by_key:
        choice = str(by_key[answer] or "deny")
        if answer == "5" and choice == "deny_feedback":
            reason = str(_prompt(stdscr, "Reason for denial: ") or "").strip()
            if not reason:
                return "deny", ""
            return "deny_feedback", reason[:2000]
        if destructive and answer == "3":
            return "deny_destructive", ""
        return choice, ""
    return "deny", ""


def _draw_approval(stdscr: Any, prompt: primitives.ApprovalPrompt) -> None:
    try:
        height, width = stdscr.getmaxyx()
    except Exception:
        return
    lines = tui_panes.approval_lines(prompt, max(1, int(width)), max(1, int(height)))
    try:
        stdscr.erase()
    except Exception:
        pass
    for index, line in enumerate(lines[:max(1, int(height))]):
        try:
            stdscr.addnstr(index, 0, line, max(1, int(width) - 1))
        except Exception:
            pass
    try:
        stdscr.refresh()
    except Exception:
        pass


def _approval_prompt(stdscr: Any, label: str, preview: str,
                     destructive: bool) -> Tuple[str, str]:
    """Interactive drawn approval overlay: numbered choices + Tab preview."""
    prompt = primitives.ApprovalPrompt(action=label, preview=preview,
                                       destructive=destructive)
    try:
        stdscr.nodelay(False)
    except Exception:
        pass
    try:
        while True:
            _draw_approval(stdscr, prompt)
            try:
                key = stdscr.getch()
            except Exception:
                return "deny", ""
            if key == -1:
                return "deny", ""
            if isinstance(key, int) and 32 <= key < 127:
                key = chr(key)
            result, payload = prompt.handle_key(key)
            if result == "decision":
                choice, reason = payload
                return str(choice or "deny"), str(reason or "")
    except KeyboardInterrupt:
        return "deny", ""
    finally:
        try:
            stdscr.nodelay(True)
        except Exception:
            pass


def _approve(stdscr: Any, state: Optional[Dict[str, Any]], label: str,
             preview: str = "", *, destructive: bool = False,
             legacy_skip_prompt: bool = False) -> Tuple[bool, str]:
    """Permission gate + numbered approval; never bypasses server confirmations."""
    manager = _permission_manager_for(state)
    action = _approval_key(label)
    decision = manager.evaluate(action, destructive=destructive)
    if decision == "allow":
        return True, ""
    if decision == "deny":
        return False, ("denied: permission mode %s; writes disabled"
                       % tui_model.permission_mode(state))
    if legacy_skip_prompt and state is None:
        return True, ""
    safe_preview = primitives.redact_preview(str(preview or ""))
    if stdscr is not None and hasattr(stdscr, "getch"):
        choice, feedback = _approval_prompt(stdscr, label, safe_preview, destructive)
    else:
        choice, feedback = _approval_prompt_via_prompt(
            stdscr, label, safe_preview, destructive)
    if choice == "allow_always" and destructive:
        choice = "deny_destructive"
    if choice == "deny_destructive":
        return False, ("denied: destructive action cannot be always allowed; "
                       "nothing was written.")
    if choice in ("allow_once", "allow_session", "allow_always"):
        manager.record(action, choice, feedback=feedback)
        if isinstance(state, dict):
            state["permission_grants"] = sorted(manager.session_grants)
            state["permission_always_grants"] = sorted(manager.always_grants)
        return True, ""
    if choice == "deny_feedback":
        if isinstance(state, dict):
            state["last_denial_feedback"] = feedback
        return False, ("denied with feedback: %s; nothing was written"
                       % (feedback or "no reason given"))
    return False, "cancelled; nothing was written."


def _render_redacted_preview(raw: Any, limit: int = 400) -> str:
    text = primitives.redact_preview(str(raw or ""))
    return text[:limit]


def _session_command(kind: str, runtime: Dict[str, Any],
                     ui: Dict[str, Any]) -> str:
    """Apply a session lifecycle command; task/run records are never touched."""
    session = runtime.get("session")
    if not isinstance(session, tui_session.TuiSession):
        return "Session journal unavailable."
    if kind == "session_replay":
        events, damaged = session.replay()
        saved = session.load_state()
        for key in ("selected", "view", "detail", "row", "composer_mode",
                    "composer_topology", "composer_workspace", "composer_history",
                    "selected_run_id", "selected_run_status", "permission_mode",
                    "permission_grants", "attention", "fullscreen",
                    "activity_tab", "quality_tab", "follow", "drawer"):
            if key in saved and key not in ("_editor",):
                ui[key] = saved[key]
        ui.pop("_editor", None)
        ui["session_id"] = session.session_id
        ui["session_events"] = len(events)
        ui["session_damaged"] = damaged
        last = str(events[-1].get("kind")) if events else "none"
        return ("Session replay: %d event(s), %d damaged record(s) skipped; "
                "last %s." % (len(events), damaged, last))
    if kind == "session_fork":
        source = session.session_id
        forked = session.fork()
        runtime["session"] = forked
        forked.append("session_forked", source=source)
        events, damaged = forked.replay()
        ui["session_id"] = forked.session_id
        ui["session_events"] = len(events)
        ui["session_damaged"] = damaged
        return "Forked session %s -> %s (%d event(s) copied)." % (
            source, forked.session_id, len(events))
    if kind == "session_rewind":
        result = session.rewind(drop_last=1)
        ui["session_id"] = session.session_id
        ui["session_events"] = result["kept"]
        ui["session_damaged"] = result["damaged"]
        return "Rewind: removed %d event(s), kept %d (damaged %d)." % (
            result["removed"], result["kept"], result["damaged"])
    if kind == "session_clear":
        result = session.rollover()
        ui["session_id"] = session.session_id
        ui["session_events"] = 0
        ui["session_damaged"] = 0
        return "Session rolled over: archived %s (%d event(s), damaged %d); journal empty." % (
            result["archived"] or "—", result["events"], result["damaged"])
    return "Unknown session command."


def _write_osc52(text: str, stream: Any = None) -> int:
    """Copy redacted text through OSC52; returns the emitted escape length."""
    escape = primitives.osc52_copy(primitives.redact_preview(str(text or "")))
    if not escape:
        return 0
    target = stream if stream is not None else sys.stdout
    try:
        target.write(escape)
        target.flush()
    except Exception:
        return 0
    return len(escape)


def _copy_selected(data: Mapping[str, Any], state: Mapping[str, Any],
                   stream: Any = None) -> str:
    row = tui_model.selected_run(data, state) or tui_model.active_run(data)
    if not isinstance(row, Mapping):
        return "No run is selected to copy."
    task_id = str(row.get("task_id") or row.get("id") or "")
    if not task_id:
        return "No run is selected to copy."
    if not _write_osc52(task_id, stream):
        return "Nothing to copy via OSC52."
    return "Copied run id %s via OSC52." % task_id


def _copy_transcript(data: Mapping[str, Any], state: Mapping[str, Any],
                     stream: Any = None) -> str:
    text, _removed = tui_model.transcript_text(data, state)
    if not text.strip():
        return "Nothing to copy via OSC52."
    escaped = _write_osc52(text, stream)
    if not escaped:
        return "Nothing to copy via OSC52 (empty or larger than the OSC52 cap)."
    return "Copied transcript via OSC52 (%d chars, redacted)." % len(
        primitives.redact_preview(text))


def _emit_attention(state: Mapping[str, Any], kind: str, message: str,
                    stream: Any = None) -> str:
    """Opt-in attention cues (bell + desktop notification + activity)."""
    if not state.get("attention"):
        return ""
    cues = (primitives.terminal_bell()
            + primitives.desktop_notification("PeerForge", message)
            + primitives.osc_activity(kind))
    target = stream if stream is not None else sys.stdout
    try:
        target.write(cues)
        target.flush()
    except Exception:
        return cues
    return cues


def _set_fullscreen_screen(enabled: bool, stream: Any = None) -> bool:
    """Alternate-screen enter/leave only on a real interactive TTY."""
    target = stream if stream is not None else sys.stdout
    try:
        if not target.isatty():
            return False
    except Exception:
        return False
    try:
        target.write("\x1b[?1049h" if enabled else "\x1b[?1049l")
        target.flush()
        return True
    except Exception:
        return False


def _clip(value: Any, width: int) -> str:
    return tui_model.clip_text(value, width)


def _fit(value: Any, width: int) -> str:
    return tui_model.fit_text(value, width)


def _human(value: Any) -> str:
    if not isinstance(value, (int, float)):
        return "—"
    amount = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if amount < 1024 or unit == "TB":
            return ("%d %s" % (amount, unit)) if unit == "B" else ("%.1f %s" % (amount, unit))
        amount /= 1024.0
    return "—"


def _now() -> str:
    return time.strftime("%H:%M:%S")


def _stamp_data(data: Mapping[str, Any]) -> str:
    value = data.get("at") if isinstance(data, Mapping) else None
    if isinstance(value, (int, float)):
        return time.strftime("%H:%M:%S", time.localtime(float(value)))
    return _now()


def _is_loopback_base(base: str) -> bool:
    parsed = urllib.parse.urlparse(str(base or ""))
    host = (parsed.hostname or "").strip().lower()
    if not host:
        return False
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _prepare_network() -> Tuple[bool, str, Dict[str, Any]]:
    """Check the configured API base is loopback and resolve the bearer key.

    The key is never put in argv, printed, or stored in rendered state; it is
    supplied to ``adverge.cli`` by its ``api_key()`` resolver (environment
    first, then the documented 0600 key file). This process environment is not
    mutated.
    """
    auth = tui_model.resolve_auth()
    base = cli.api_base()
    if not _is_loopback_base(base):
        return False, ("non_loopback_base: ADVERGE_API_BASE %s is not a loopback "
                       "endpoint; the TUI refuses to send credentials off-host" % base), auth
    return True, "", auth


def _safe_get(path: str, data: Dict[str, Any],
              auth: Optional[Mapping[str, Any]] = None) -> Tuple[Any, Optional[str]]:
    """Read one optional route; errors are named in data, never fabricated."""
    try:
        return cli.api_get(path), None
    except SystemExit as exc:
        message = tui_model.error_message(exc, auth)
        info = tui_model.classify_error(exc)
        errors = data.setdefault("route_errors", {})
        errors[path] = message
        if info["kind"] == "auth_required":
            data["auth_error"] = message
        return None, message


def _fetch() -> Dict[str, Any]:
    """Read the same endpoints the web board reads. No local aggregation.

    The original six projection routes are required (a failure there is the
    frame's error). The operator console's additional reads are best-effort:
    each missing route renders ``—`` with its named refusal instead of failing
    the whole console or inventing a zero.
    """
    ok, reason, auth = _prepare_network()
    if not ok:
        raise SystemExit(reason)
    observability = cli.api_get(
        "/observability?limit=200&window_minutes=1440&bucket_minutes=60")
    health = cli.api_get("/health")
    queue = cli.api_get("/queue/depth")
    providers: Dict[str, Any] = {}
    routes: Dict[str, Any] = {}
    try:
        providers = cli.api_get("/settings/providers")
        routes = cli.api_get("/settings/harness-status")
    except SystemExit:
        providers, routes = {}, {}
    try:
        agents = cli.api_get("/agents")
    except SystemExit:
        agents = {}
    data: Dict[str, Any] = {
        "observability": observability,
        "health": health,
        "queue": queue,
        "agents": agents,
        "providers": providers,
        "routes": routes,
        "at": time.time(),
        "error": None,
        "auth_source": auth.get("source") or "none",
        "route_base": cli.api_base(),
        "route_errors": {},
    }
    extras = (
        ("runs", "/runs"),
        ("modes", "/modes"),
        ("agent_plan", "/agent-plan"),
        ("workspace", "/workspace"),
        ("review_queue", "/review/queue?status=pending&page_size=100"),
        ("quality_summary", "/quality/summary"),
        ("cost_summary", "/cost/summary"),
        ("config", "/config"),
        ("contract", "/run-contract"),
        ("runtime", "/runtime/status"),
        ("sources", "/sources"),
    )
    for key, path in extras:
        payload, _error = _safe_get(path, data, auth)
        if payload is not None:
            data[key] = payload
    return data


def _fetch_sanitize(policy: str = SANITIZE_POLICY) -> Dict[str, Any]:
    """The read-only sanitation report, fetched only when its view is opened.

    It is not part of ``_fetch`` because the report walks every saved input; a
    five-second refresh must not turn into a corpus scan. Nothing here writes.
    """
    try:
        report = cli.api_get("/system/sanitize?policy=" + policy)
    except SystemExit as exc:
        return {"error": str(exc), "policy": policy}
    if not isinstance(report, dict):
        return {"error": "the sanitation route returned no report", "policy": policy}
    return report


def _band(obs: Dict[str, Any]) -> str:
    totals = obs.get("totals") or {}
    return ("RUNS %s  EVENTS %s  FAILED %s  INTERRUPTED %s  "
            "ARTEFACTS %s  PHASES %s" % (
                cli._fmt_num(totals.get("runs")),
                cli._fmt_num(totals.get("events")),
                cli._fmt_num(totals.get("failed")),
                cli._fmt_num(totals.get("interrupted")),
                cli._fmt_num(totals.get("artefacts")),
                cli._fmt_num(totals.get("phases"))))


def _flow(obs: Dict[str, Any], width: int) -> List[str]:
    stages = obs.get("flow") or []
    if not stages:
        return ["No flow stages were recorded."]
    parts = ["%s %s/%s" % (
        stage.get("label") or stage.get("key"),
        cli._fmt_num(stage.get("completed")),
        cli._fmt_num(stage.get("total"))) for stage in stages]
    line = " > ".join(parts)
    if len(line) > width:
        line = line[: max(0, width - 1)] + "~"
    return ["DATA FLOW", line]


def _spark(obs: Dict[str, Any]) -> str:
    buckets = obs.get("buckets") or []
    peak = max([int(row.get("total") or 0) for row in buckets] or [0])
    scale = " .,:;irsXA253hMHGS#9B&@"
    if not peak:
        return "No events in the window."
    return "".join(
        scale[min(len(scale) - 1,
                  int((int(row.get("total") or 0) / peak) * (len(scale) - 1)))]
        for row in buckets)


def _table(headers: List[str], rows: List[List[Any]], widths: List[int]) -> List[str]:
    lines = ["  ".join(_fit(head, widths[i]) for i, head in enumerate(headers)).rstrip()]
    for row in rows:
        lines.append("  ".join(
            _fit(cell, widths[i]) for i, cell in enumerate(row)).rstrip())
    return lines


def _jobs(obs: Dict[str, Any], width: int, height: int) -> List[str]:
    jobs = (obs.get("jobs") or [])[:height]
    if not jobs:
        return ["RUN JOBS", "No runs recorded yet."]
    widths = [10, 7, 10, 6, 6, 9]
    rows = [[
        str(row.get("task_id") or "—")[:12],
        row.get("mode") or "—",
        row.get("status") or "unknown",
        "%s/%s" % (cli._fmt_num(row.get("completed")),
                   cli._fmt_num(row.get("phases"))),
        cli._fmt_duration_ms(row.get("duration_ms")),
        cli._fmt_money(row.get("cost_usd")),
    ] for row in jobs]
    lines = ["RUN JOBS"]
    lines.extend(_table(["RUN", "MODE", "STATUS", "PHASE", "DUR", "COST"], rows, widths))
    return [line[:width] for line in lines]


def _events(obs: Dict[str, Any], width: int, height: int) -> List[str]:
    events = (obs.get("events") or [])[:height]
    if not events:
        return ["EVENT LEDGER", "No events match the current window."]
    widths = [9, 5, 14, max(8, width - 9 - 5 - 14 - 8 - 8), 8]
    rows = [[
        _clock(row.get("at")),
        row.get("severity") or "—",
        row.get("kind") or "—",
        str(row.get("message") or "—")[: widths[3]],
        row.get("ref") or "—",
    ] for row in events]
    lines = ["EVENT LEDGER"]
    lines.extend(_table(["TIME", "SEV", "KIND", "MESSAGE", "REF"], rows, widths))
    return [line[:width] for line in lines]


def _clock(value: Any) -> str:
    stamp = cli._fmt_time(value)
    return stamp[11:] if len(stamp) >= 19 else stamp


def _checks(obs: Dict[str, Any], width: int) -> List[str]:
    checks = obs.get("checks") or []
    if not checks:
        return ["HEALTH CHECKS", "No checks measured."]
    lines = ["HEALTH CHECKS"]
    for row in checks:
        lines.append(_fit("%s %s  %s" % (
            row.get("mark") or "—", row.get("label") or "—",
            row.get("meta") or "—"), width).rstrip())
    return lines


def _rail(data: Dict[str, Any], selected: int) -> List[str]:
    obs = data.get("observability") or {}
    totals = obs.get("totals") or {}
    health = data.get("health") or {}
    queue = data.get("queue") or {}
    agents = data.get("agents") or {}
    lines = ["SURFACES", "-" * RAIL]
    for index, (number, title, hint) in enumerate(SURFACES):
        marker = ">" if index == selected else " "
        lines.append(_fit("%s %s %s" % (marker, number, title), RAIL).rstrip())
        lines.append(_fit("     %s" % hint, RAIL).rstrip())
    lines.append("-" * RAIL)
    lines.append("FACTS")
    queue_text = "%s/%s" % (
        cli._fmt_num(queue.get("depth")), cli._fmt_num(queue.get("max_depth")))
    lines.append(_fit("queue    %s" % queue_text, RAIL).rstrip())
    lines.append(_fit("runs     %s" % cli._fmt_num(totals.get("runs")), RAIL).rstrip())
    lines.append(_fit("events   %s" % cli._fmt_num(totals.get("events")), RAIL).rstrip())
    lines.append(_fit("health   %s" % (health.get("status") or "—"), RAIL).rstrip())
    agent_rows = agents.get("agents") if isinstance(agents, dict) else None
    agent_count = (len(agent_rows) if isinstance(agent_rows, list)
                   else (agents.get("present") if isinstance(agents, dict) else None))
    lines.append(_fit("agents   %s" % cli._fmt_num(agent_count), RAIL).rstrip())
    lines.append("-" * RAIL)
    lines.append(_fit("v9.10 · local only", RAIL).rstrip())
    return [line.ljust(RAIL) for line in lines]


def _focus(data: Dict[str, Any], width: int, height: int) -> List[str]:
    obs = data.get("observability") or {}
    if data.get("error"):
        return ["OBSERVABILITY", "The projection is unavailable.",
                str(data["error"])[:width]]
    lines = [
        _fit("PEERFORGE v9.10 · OBSERVABILITY · %s" % _stamp_data(data), width).rstrip(),
        "-" * width,
        _fit(_band(obs), width).rstrip(),
        "",
    ]
    lines.extend(_flow(obs, width))
    lines.append("")
    lines.append("EVENT TIMELINE")
    lines.append(_fit(_spark(obs), width).rstrip())
    lines.append("")
    remaining = max(1, height - len(lines) - 2)
    lines.extend(_jobs(obs, width, max(2, remaining // 2)))
    lines.append("")
    lines.extend(_events(obs, width, max(2, remaining // 2)))
    return [line[:width].ljust(width) for line in lines]


def _inspector(data: Dict[str, Any], width: int, selected: int = 0) -> List[str]:
    obs = data.get("observability") or {}
    totals = obs.get("totals") or {}
    health = data.get("health") or {}
    queue = data.get("queue") or {}
    lines = [
        "INSPECTOR".ljust(width),
        "-" * width,
        "SCOPE",
        _fit("surface   overview", width).rstrip(),
        _fit("sub       activity", width).rstrip(),
        _fit("window    %sm" % (obs.get("window_minutes") or "—"), width).rstrip(),
        "",
        "PROVENANCE · CELL SOURCES",
        _fit("run /runs · stage /status/{id}", width).rstrip(),
        _fit("agents /runtime/status · spend /cost/summary", width).rstrip(),
        _fit("checks /quality/summary · queue /queue/depth", width).rstrip(),
        _fit("context /config · conn /health", width).rstrip(),
        "",
        "BOUNDARY",
        _fit("Reads /tasks, events.jsonl,", width).rstrip(),
        _fit("execugraph.json, and files.", width).rstrip(),
        _fit("Writes nothing.", width).rstrip(),
        "",
        "FLOW",
        _fit("Sources > Work > Runs", width).rstrip(),
        _fit("> Review > Quality > Cost", width).rstrip(),
        "",
    ]
    lines.extend(_checks(obs, width))
    lines.extend([
        "",
        "HEALTH",
        _fit("connection  %s" % (
            "auth_required" if data.get("auth_error")
            else "live" if health.get("status") else "—"), width).rstrip(),
        _fit("auth source %s" % (data.get("auth_source") or "—"), width).rstrip(),
        _fit("daemon      %s" % (health.get("status") or "—"), width).rstrip(),
        _fit("queue       %s/%s" % (
            cli._fmt_num(queue.get("depth")),
            cli._fmt_num(queue.get("max_depth"))), width).rstrip(),
        _fit("failed      %s" % cli._fmt_num(totals.get("failed")), width).rstrip(),
        _fit("interrupted %s" % cli._fmt_num(totals.get("interrupted")), width).rstrip(),
        "",
        "LATEST",
        _fit("updated     %s" % _stamp_data(data), width).rstrip(),
        _fit("version     9.10", width).rstrip(),
        _fit("route       #/%s/%s" % (
            SURFACES[selected][1].lower(), DEFAULT_SUBS[selected]), width).rstrip(),
    ])
    return [_fit(line, width) for line in lines]


def _provider_rows(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    payload = data.get("providers") or {}
    rows = payload.get("providers") if isinstance(payload, dict) else None
    return rows if isinstance(rows, list) else []


def _route_rows(data: Dict[str, Any]) -> Dict[str, Any]:
    payload = data.get("routes") or {}
    rows = payload.get("statuses") if isinstance(payload, dict) else None
    return rows if isinstance(rows, dict) else {}


def _providers_focus(data: Dict[str, Any], width: int, height: int,
                     selected: int) -> List[str]:
    records = _provider_rows(data)
    routes = _route_rows(data)
    routable = sum(1 for row in routes.values() if row.get("schedulable"))
    lines = [
        _fit("PROVIDERS · %d record(s) · %d/%d routable" % (
            len(records), routable, len(routes)), width).rstrip(),
        "-" * width,
        _fit("  #  RECORD                KEY      PROTOCOL   MODELS", width).rstrip(),
    ]
    if not records:
        lines.append(_fit("  No provider records. Press a to add one.", width).rstrip())
    for index, row in enumerate(records[:max(1, height - 18)]):
        marker = ">" if index == selected else " "
        lines.append(_fit("%s %02d %-20s %-8s %-10s %s" % (
            marker, index + 1,
            str(row.get("id") or "—")[:20],
            str(row.get("key_state") or "—")[:8],
            str(row.get("api_protocol") or "—")[:10],
            row.get("model_count", 0)), width).rstrip())
    lines.append("")
    lines.append(_fit("HARNESS ROUTES", width).rstrip())
    if not routes:
        lines.append(_fit("  No harness routes were read.", width).rstrip())
    for harness in sorted(routes)[:max(1, height - len(lines) - 4)]:
        row = routes[harness]
        lines.append(_fit("  %-10s %-18s %-8s %s" % (
            harness[:10],
            (str(row.get("provider_id") or "—"))[:18],
            str(row.get("key_state") or "—")[:8],
            "READY" if row.get("schedulable") else "BLOCKED"), width).rstrip())
    lines.append("")
    lines.append(_fit("a add k key d delete b bind u unbind p close", width).rstrip())
    return [line[:width].ljust(width) for line in lines]


def _providers_inspector(data: Dict[str, Any], width: int,
                         selected: int) -> List[str]:
    records = _provider_rows(data)
    record = records[selected] if 0 <= selected < len(records) else {}
    lines = [
        "PROVIDERS".ljust(width), "-" * width,
        "SELECTED",
        _fit("record    %s" % (record.get("id") or "—"), width).rstrip(),
        _fit("display   %s" % (record.get("display_name") or "—"), width).rstrip(),
        _fit("protocol  %s" % (record.get("api_protocol") or "—"), width).rstrip(),
        _fit("endpoint  %s" % (record.get("base_url") or "—"), width).rstrip(),
        _fit("key       %s" % (record.get("key_state") or "—"), width).rstrip(),
        _fit("models    %s" % (record.get("model_count", "—")), width).rstrip(),
        _fit("sets      %s curated · %s free" % (
            record.get("curated_count", "—"), record.get("free_count", "—")), width).rstrip(),
        _fit("default   %s (%s)" % (
            record.get("model") or "—", record.get("default_status") or "—"), width).rstrip(),
        "",
        "ACTIONS",
        _fit("a  add a provider", width).rstrip(),
        _fit("k  set its key (hidden input)", width).rstrip(),
        _fit("d  delete it", width).rstrip(),
        _fit("f  fetch models and save the list on the record", width).rstrip(),
        _fit("s  show or set the curated / free sets", width).rstrip(),
        _fit("b  bind a harness", width).rstrip(),
        _fit("u  unbind a harness", width).rstrip(),
        _fit("↑↓ select a record", width).rstrip(),
        "",
        "BOUNDARY",
        _fit("Writes /settings/providers", width).rstrip(),
        _fit("and /settings/mappings.", width).rstrip(),
        _fit("A key is write-only; the", width).rstrip(),
        _fit("terminal never echoes it.", width).rstrip(),
        "",
        "STATUS",
        _fit("Reads the daemon; writes", width).rstrip(),
        _fit("apply to the next run.", width).rstrip(),
    ]
    return [line[:width].ljust(width) for line in lines]


def _sanitation_focus(data: Dict[str, Any], width: int, height: int) -> List[str]:
    """The whole-corpus sanitation report: counts, reclaimable bytes, groups."""
    report = data.get("sanitize") or {}
    policy = report.get("policy") or SANITIZE_POLICY
    lines = [
        _fit("SANITATION CHECK · %s · saved task inputs" % policy, width).rstrip(),
        "-" * width,
    ]
    if report.get("error"):
        lines.append(_fit("The sanitation report is unavailable.", width).rstrip())
        lines.append(_fit(str(report["error"]), width).rstrip())
        return [line[:width].ljust(width) for line in lines]
    counts = report.get("counts") or {}
    lines.append(_fit(
        "ITEMS %s  GROUPS %s  RELATIONS %s" % (
            cli._fmt_num(counts.get("items")), cli._fmt_num(counts.get("groups")),
            cli._fmt_num(counts.get("relations"))), width).rstrip())
    lines.append(_fit(
        "DROPPED %s  RECLAIMABLE %s" % (
            cli._fmt_num(counts.get("dropped")),
            _human(report.get("reclaimable"))), width).rstrip())
    lines.append("")
    groups = report.get("groups") or []
    if not counts.get("items"):
        lines.append(_fit("The corpus is empty: no task inputs have been saved yet.",
                          width).rstrip())
    elif not groups:
        lines.append(_fit("No duplicate groups: every saved input is distinct.",
                          width).rstrip())
    room = max(1, height - len(lines) - 5)
    for index, group in enumerate(groups[:room]):
        lines.append(_fit("GROUP %d · %s · task %s · reclaimable %s" % (
            index + 1, group.get("group") or "—", group.get("task") or "—",
            _human(group.get("reclaimable"))), width).rstrip())
        for ident in (group.get("keep") or [])[:2]:
            lines.append(_fit("  keep   %s" % ident, width).rstrip())
        for row in (group.get("drop") or [])[:3]:
            if isinstance(row, dict):
                lines.append(_fit("  drop   %s (%s)" % (
                    row.get("id"), _human(row.get("bytes"))), width).rstrip())
        if not group.get("drop"):
            for ident in (group.get("notify") or [])[:3]:
                lines.append(_fit("  flag   %s" % ident, width).rstrip())
    if len(groups) > room:
        lines.append(_fit("… and %d more group(s)" % (len(groups) - room),
                          width).rstrip())
    lines.append("")
    lines.append(_fit("Scan only: task inputs have no", width).rstrip())
    lines.append(_fit("trash; nothing was deleted.", width).rstrip())
    return [line[:width].ljust(width) for line in lines]


def _sanitation_inspector(data: Dict[str, Any], width: int) -> List[str]:
    """The boundary pane: what the check reads, what it will never write."""
    report = data.get("sanitize") or {}
    policy = report.get("policy") or SANITIZE_POLICY
    lines = [
        "SANITATION".ljust(width), "-" * width,
        "SCOPE",
        _fit("surface   sources", width).rstrip(),
        _fit("read      /system/sanitize", width).rstrip(),
        _fit("policy    %s" % policy, width).rstrip(),
        "",
        "BOUNDARY",
        _fit("Reads saved task inputs.", width).rstrip(),
        _fit("Writes nothing.", width).rstrip(),
        _fit("No apply: task inputs have", width).rstrip(),
        _fit("no trash; deleting a task", width).rstrip(),
        _fit("is its retention.", width).rstrip(),
        "",
        "CONTROLS",
        _fit("c  close this view", width).rstrip(),
        _fit("r  rescan", width).rstrip(),
        _fit("q  quit", width).rstrip(),
    ]
    return [line[:width].ljust(width) for line in lines]


def _surface_focus(data: Dict[str, Any], width: int, height: int,
                   selected: int, view: int, provider_selection: int,
                   ui: Mapping[str, Any]) -> Tuple[List[str], List[str]]:
    """Focus and inspector lines for the active surface/view."""
    if view == 1:
        focus = _providers_focus(data, width, height, provider_selection)
        inspector = _providers_inspector(data, INSPECTOR - 2, provider_selection)
        return focus, inspector
    if view == 2:
        focus = _sanitation_focus(data, width, height)
        inspector = _sanitation_inspector(data, INSPECTOR - 2)
        return focus, inspector
    overlay = str(ui.get("overlay") or "")
    if overlay == "help":
        focus = tui_panes.help_lines(width, height)
        inspector = tui_panes.inspector_lines(data, INSPECTOR - 2, selected, ui)
        return focus, inspector
    if overlay == "palette":
        focus = tui_panes.palette_lines(data, width, height, ui)
        inspector = tui_panes.inspector_lines(data, INSPECTOR - 2, selected, ui)
        return focus, inspector
    if overlay == "approval":
        focus = tui_panes.approval_lines(
            tui_model.approval_prompt_from_state(ui), width, height)
        inspector = tui_panes.inspector_lines(data, INSPECTOR - 2, selected, ui)
        return focus, inspector
    if overlay == "context":
        focus = tui_panes.context_lines(data, width, height, ui)
        inspector = tui_panes.inspector_lines(data, INSPECTOR - 2, selected, ui)
        return focus, inspector
    if overlay == "completion":
        focus = tui_panes.completion_lines(data, width, height, ui)
        inspector = tui_panes.inspector_lines(data, INSPECTOR - 2, selected, ui)
        return focus, inspector
    if overlay == "transcript":
        focus = tui_panes.transcript_lines(data, width, height, ui)
        inspector = tui_panes.inspector_lines(data, INSPECTOR - 2, selected, ui)
        return focus, inspector
    if selected == 0:
        return _focus(data, width, height), _inspector(data, INSPECTOR - 2, selected)
    if selected == 1:
        return (tui_panes.work_focus(data, width, height, ui),
                tui_panes.inspector_lines(data, INSPECTOR - 2, selected, ui))
    if selected == 2:
        return (tui_panes.sources_focus(data, width, height, ui),
                tui_panes.inspector_lines(data, INSPECTOR - 2, selected, ui))
    if selected == 3:
        return (tui_panes.review_focus(data, width, height, ui),
                tui_panes.inspector_lines(data, INSPECTOR - 2, selected, ui))
    if selected == 4:
        return (tui_panes.runs_focus(data, width, height, ui),
                tui_panes.inspector_lines(data, INSPECTOR - 2, selected, ui))
    if selected == 5:
        return (tui_panes.quality_focus(data, width, height, ui),
                tui_panes.quality_inspector(data, INSPECTOR - 2, ui))
    if selected == 6:
        return (tui_panes.cost_focus(data, width, height, ui),
                tui_panes.inspector_lines(data, INSPECTOR - 2, selected, ui))
    return (tui_panes.settings_focus(data, width, height, ui),
            tui_panes.inspector_lines(data, INSPECTOR - 2, selected, ui))


def render_frame(data: Dict[str, Any], width: int = 120,
                 height: int = 40, selected: int = 0, view: int = 0,
                 provider_selection: int = 0, message: str = "",
                 ui: Optional[Mapping[str, Any]] = None) -> List[str]:
    """Render one native prompt-first frame (no rail/inspector columns)."""
    requested_width = int(width)
    width = max(20, requested_width)
    height = max(8, int(height))
    state: Dict[str, Any] = dict(ui or {})
    state.setdefault("selected", selected)
    state.setdefault("view", view)
    state.setdefault("drawer", False)
    state["suggestion"] = (tui_model.next_suggestion(data) or {}).get("label", "") \
        if state.get("suggestion") is None or isinstance(state.get("suggestion"), str) \
        else state.get("suggestion")
    header = tui_panes.top_strip(data, width, state, selected, view).rstrip()
    body_height = max(1, height - 6)
    if view == 1:
        focus = _providers_focus(data, width, body_height, provider_selection)
        inspector = _providers_inspector(data, width, provider_selection)
    elif view == 2:
        focus = _sanitation_focus(data, width, body_height)
        inspector = _sanitation_inspector(data, width)
    else:
        focus, inspector = _surface_focus(
            data, width, body_height, selected, view, provider_selection, state)
    if state.get("drawer"):
        transcript = ["Details"] + list(inspector)
    else:
        transcript = []
        for line in list(focus):
            stripped = str(line).strip()
            if stripped and set(stripped) <= {"-", "─", "="}:
                continue
            transcript.append(line)
    if message:
        transcript.append("! " + str(message))
    if requested_width < MIN_TERMINAL_WIDTH:
        transcript.insert(0, "! terminal below 80x24 — output clipped honestly")
    prompt = str(state.get("composer_text") or "")
    chips = [
        "mode: %s" % (state.get("composer_mode") or "config default"),
        "topology: %s" % (state.get("composer_topology") or "config default"),
        "permission: %s" % (state.get("permission_mode") or "confirm"),
        "workspace: %s" % (state.get("composer_workspace") or "default"),
    ]
    if state.get("suggestion"):
        chips.append("next: %s" % str(state["suggestion"]))
    if state.get("fullscreen"):
        chips.append("fullscreen")
    hint = ("Enter send · Alt+Enter newline · Tab accept · Esc cancel · "
            "/ commands · : palette · Ctrl-C quit")
    return [line for line in render_shell(
        header=header, transcript=transcript, width=width, height=height,
        prompt_text=prompt, chips=chips, hint=hint,
        footer=tui_panes.bottom_strip(data, width, state).rstrip(),
        tail=False,
    )]


def render_resize_warning(width: int, height: int) -> List[str]:
    """The deterministic warning screen for an interactive terminal < 80x24."""
    lines = [
        "",
        "  TERMINAL TOO SMALL",
        "  need at least 80 x 24 cells; have %d x %d" % (int(width), int(height)),
        "  resize the terminal to continue; no service action was taken",
        "",
        "  q quit  ·  r refresh",
    ]
    return [_fit(line, max(1, int(width))) for line in lines[:max(1, int(height))]]


def print_once(width: int = 120, height: int = 40, view: int = 0) -> int:
    had_key = "ADVERGE_API_KEY" in os.environ
    previous_key = os.environ.get("ADVERGE_API_KEY")
    try:
        return _print_once_inner(width, height, view)
    finally:
        # Keep the one-shot snapshot side-effect free for the calling process.
        if had_key:
            os.environ["ADVERGE_API_KEY"] = previous_key or ""
        else:
            os.environ.pop("ADVERGE_API_KEY", None)


def _print_once_inner(width: int, height: int, view: int) -> int:
    ok, reason, auth = _prepare_network()
    if not ok:
        data: Dict[str, Any] = {
            "error": reason, "error_info": tui_model.classify_error(reason),
            "observability": {}, "health": {}, "queue": {}, "agents": {},
            "providers": {}, "routes": {}, "at": time.time(),
            "auth_source": auth.get("source") or "none",
            "route_base": cli.api_base(),
            "route_errors": {},
        }
    else:
        try:
            data = _fetch()
        except SystemExit as exc:
            message = tui_model.error_message(exc, auth)
            info = tui_model.classify_error(exc)
            data = {"error": message, "error_info": info,
                    "observability": {}, "health": {}, "queue": {},
                    "agents": {}, "providers": {}, "routes": {},
                    "at": time.time(),
                    "auth_source": auth.get("source") or "none",
                    "route_base": cli.api_base(), "route_errors": {}}
            if info["kind"] == "auth_required":
                data["auth_error"] = message
    if view == 2:
        data["sanitize"] = _fetch_sanitize()
    for line in render_frame(data, width, height, 0, view):
        print(line)
    return 0


def _prompt(stdscr: Any, label: str, *, secret: bool = False) -> str:
    """One line of input at the bottom of the screen. Empty means cancel."""
    import curses

    height, width = stdscr.getmaxyx()
    curses.curs_set(1)
    try:
        if secret:
            curses.noecho()
        else:
            curses.echo()
        stdscr.nodelay(False)
        stdscr.move(height - 1, 0)
        stdscr.clrtoeol()
        stdscr.addnstr(height - 1, 0, label[: max(0, width - 2)], width - 2)
        stdscr.refresh()
        raw = stdscr.getstr(height - 1, min(len(label), max(0, width - 2)), 240)
        return raw.decode("utf-8", "replace").strip() if raw else ""
    except (curses.error, KeyboardInterrupt):
        return ""
    finally:
        curses.noecho()
        curses.curs_set(0)
        stdscr.nodelay(True)


def _provider_add(stdscr: Any, state: Optional[Dict[str, Any]] = None) -> str:
    if state is not None and tui_model.permission_mode(state) == "read_only":
        return "denied: permission mode read_only; writes disabled"
    record_id = _prompt(stdscr, "Provider id (slug): ")
    if not record_id:
        return "Add cancelled; nothing was written."
    display = _prompt(stdscr, "Display name: ") or record_id
    base_url = _prompt(stdscr, "Base URL: ")
    protocol = _prompt(stdscr, "Protocol [openai-chat]: ") or "openai-chat"
    key = _prompt(stdscr, "API key (blank for none): ", secret=True)
    model = _prompt(stdscr, "Default model (blank for none): ")
    loopback = base_url.lower().startswith(
        ("http://127.0.0.1", "http://localhost", "http://[::1]"))
    payload: Dict[str, Any] = {
        "id": record_id, "provider": record_id, "display_name": display,
        "base_url": base_url, "api_protocol": protocol,
        "models": ([{"id": model, "name": model}] if model else []),
        "model": model,
        "key_required": bool(key) or not loopback,
    }
    if key:
        payload["api_key"] = key
    approved, refusal = _approve(
        stdscr, state, "add provider %s" % record_id,
        "provider %s (%s) protocol=%s key=%s model=%s" % (
            record_id, base_url, protocol, "present (hidden)" if key else "none",
            model or "—"),
        legacy_skip_prompt=True)
    if not approved:
        return refusal or "Add cancelled; nothing was written."
    try:
        response = cli.api_post("/settings/providers", payload)
    except SystemExit as exc:
        return str(exc)
    row = response.get("provider") or {}
    return "Provider %s saved (%s)." % (row.get("id"), row.get("key_state"))


def _provider_key(stdscr: Any, record_id: str,
                  state: Optional[Dict[str, Any]] = None) -> str:
    if state is not None and tui_model.permission_mode(state) == "read_only":
        return "denied: permission mode read_only; writes disabled"
    if not record_id:
        return "No record is selected."
    key = _prompt(stdscr, "API key for %s (hidden): " % record_id, secret=True)
    if not key:
        return "Key unchanged."
    approved, refusal = _approve(
        stdscr, state, "update provider key %s" % record_id,
        "PUT /settings/providers/%s api_key=<hidden>" % record_id,
        legacy_skip_prompt=True)
    if not approved:
        return refusal or "Key update cancelled; nothing was written."
    try:
        cli.api_put("/settings/providers/" + record_id, {"api_key": key})
    except SystemExit as exc:
        return str(exc)
    return "Key stored for %s; it is not echoed." % record_id


def _provider_delete(stdscr: Any, record_id: str,
                     state: Optional[Dict[str, Any]] = None) -> str:
    if state is not None and tui_model.permission_mode(state) == "read_only":
        return "denied: permission mode read_only; writes disabled"
    if not record_id:
        return "No record is selected."
    approved, refusal = _approve(
        stdscr, state, "delete provider %s" % record_id,
        "DELETE /settings/providers/%s?force=1 (unbinds harnesses)" % record_id,
        destructive=True)
    if not approved:
        return refusal or "Delete cancelled."
    try:
        cli.api_delete("/settings/providers/" + record_id + "?force=1")
    except SystemExit as exc:
        return str(exc)
    return "Provider %s deleted." % record_id


def _provider_fetch(stdscr: Any, record_id: str,
                    state: Optional[Dict[str, Any]] = None) -> str:
    """Fetch the selected record's model list and save it on the record.

    The web form keeps a fetched list as a draft until the record is saved; the
    TUI has no draft, so one key writes it (the same list the Routing model
    picker then offers). The default model is kept when the endpoint still
    publishes it, else the first row is used.
    """
    if state is not None and tui_model.permission_mode(state) == "read_only":
        return "denied: permission mode read_only; writes disabled"
    if not record_id:
        return "No record is selected."
    listed = cli.api_get("/settings/providers").get("providers") or []
    if not any(row.get("id") == record_id for row in listed):
        return "No record with id %s." % record_id
    approved, refusal = _approve(
        stdscr, state, "fetch models for provider %s" % record_id,
        "POST /settings/providers/discover provider_id=%s; saves the model list"
        % record_id, legacy_skip_prompt=True)
    if not approved:
        return refusal or "Fetch cancelled; nothing was written."
    try:
        fetched = cli.api_post("/settings/providers/discover",
                               {"provider_id": record_id})
    except SystemExit as exc:
        return str(exc)
    rows = [row for row in fetched.get("models", []) if row.get("id")]
    if not rows:
        return "%s published no models; nothing saved." % record_id
    current = next((row for row in listed if row.get("id") == record_id), {})
    stored = []
    for row in rows:
        entry = {"id": row["id"], "name": row.get("name") or row["id"]}
        if row.get("context_window"):
            entry["context_window"] = row["context_window"]
        stored.append(entry)
    ids = [row["id"] for row in stored]
    model = str(current.get("model") or "")
    if model not in ids:
        model = ids[0]
    try:
        cli.api_put("/settings/providers/" + record_id, {
            "provider": current.get("provider"),
            "display_name": current.get("display_name"),
            "base_url": current.get("base_url"),
            "api_protocol": current.get("api_protocol"),
            "api_key_env": current.get("api_key_env") or "",
            "key_required": current.get("key_required", True),
            "models": stored,
            "model": model,
        })
    except SystemExit as exc:
        return str(exc)
    return "%s: saved %d model(s) · default %s." % (record_id, len(stored), model)


def _provider_selection(stdscr: Any, record_id: str,
                        state: Optional[Dict[str, Any]] = None) -> str:
    """Show, then optionally set, the curated and free subsets of one record.

    Both subsets name members of the record's one saved list; a name it does not
    save is refused by the service, not by a second parser here. A blank answer
    keeps a subset, so the two prompts can be answered independently.
    """
    if not record_id:
        return "No record is selected."
    if state is not None and tui_model.permission_mode(state) == "read_only":
        return "denied: permission mode read_only; writes disabled"
    listed = cli.api_get("/settings/providers").get("providers") or []
    current = next((row for row in listed if row.get("id") == record_id), None)
    if current is None:
        return "No record with id %s." % record_id
    saved = [str(row.get("id")) for row in current.get("models") or []]
    if not saved:
        return "%s has no saved model list; press f first." % record_id
    curated = [str(m) for m in current.get("curated") or []]
    free = [str(m) for m in current.get("free") or []]
    answer = _prompt(stdscr, "Curated ids for %s [%s]: " % (
        record_id, ",".join(curated) or "none"))
    new_curated = cli._split_ids(answer) if answer else None
    answer = _prompt(stdscr, "Free ids [%s]: " % (",".join(free) or "none"))
    new_free = cli._split_ids(answer) if answer else None
    if new_curated is None and new_free is None:
        return "%s: curated %d · free %d (unchanged)." % (
            record_id, len(curated), len(free))
    payload: Dict[str, Any] = {}
    if new_curated is not None:
        payload["curated"] = new_curated
    if new_free is not None:
        payload["free"] = new_free
    approved, refusal = _approve(
        stdscr, state, "update model selection for provider %s" % record_id,
        "curated=%s free=%s" % (payload.get("curated"), payload.get("free")),
        legacy_skip_prompt=True)
    if not approved:
        return refusal or "Selection cancelled; nothing was written."
    try:
        response = cli.api_post("/settings/providers/" + record_id + "/selection",
                                payload)
    except SystemExit as exc:
        return str(exc)
    return "%s: curated %d · free %d saved." % (
        record_id, len(response.get("curated") or []), len(response.get("free") or []))


def _provider_bind(stdscr: Any, state: Optional[Dict[str, Any]] = None) -> str:
    if state is not None and tui_model.permission_mode(state) == "read_only":
        return "denied: permission mode read_only; writes disabled"
    harness = _prompt(stdscr, "Harness id: ")
    if not harness:
        return "Bind cancelled."
    provider = _prompt(stdscr, "Provider record id: ")
    if not provider:
        return "Bind cancelled."
    model = _prompt(stdscr, "Model id: ")
    approved, refusal = _approve(
        stdscr, state, "bind harness %s" % harness,
        "PUT /settings/mappings/%s provider_id=%s model_id=%s" % (
            harness, provider, model or "—"),
        legacy_skip_prompt=True)
    if not approved:
        return refusal or "Bind cancelled."
    try:
        cli.api_put("/settings/mappings/" + harness, {
            "provider_id": provider, "model_id": model, "enabled": True})
    except SystemExit as exc:
        return str(exc)
    return "%s bound to %s%s." % (harness, provider,
                                  (" · " + model) if model else "")


def _provider_unbind(stdscr: Any, state: Optional[Dict[str, Any]] = None) -> str:
    if state is not None and tui_model.permission_mode(state) == "read_only":
        return "denied: permission mode read_only; writes disabled"
    harness = _prompt(stdscr, "Harness id: ")
    if not harness:
        return "Unbind cancelled."
    approved, refusal = _approve(
        stdscr, state, "unbind harness %s" % harness,
        "DELETE /settings/mappings/%s (back to configured default)" % harness,
        destructive=True, legacy_skip_prompt=True)
    if not approved:
        return refusal or "Unbind cancelled."
    try:
        cli.api_delete("/settings/mappings/" + harness)
    except SystemExit as exc:
        return str(exc)
    return "%s is back on its configured default." % harness


def _review_rows_in(data: Mapping[str, Any]) -> List[Dict[str, Any]]:
    payload = data.get("review_queue")
    if not isinstance(payload, Mapping):
        payload = data.get("review")
    rows = payload.get("items") if isinstance(payload, Mapping) else None
    if not isinstance(rows, list):
        return []
    return [row for row in rows if isinstance(row, dict)]


def _source_rows_in(data: Mapping[str, Any]) -> List[Dict[str, Any]]:
    payload = data.get("sources")
    rows = payload.get("items") if isinstance(payload, Mapping) else None
    if not isinstance(rows, list):
        return []
    return [row for row in rows if isinstance(row, dict)]


def _default_mode(data: Mapping[str, Any]) -> str:
    payload = data.get("modes")
    modes = payload.get("modes") if isinstance(payload, Mapping) else None
    if isinstance(modes, Mapping) and modes:
        return "swarm_convergence" if "swarm_convergence" in modes else str(next(iter(modes)))
    if isinstance(modes, list) and modes:
        first = modes[0]
        return str(first.get("id") if isinstance(first, Mapping) else first)
    return "swarm_convergence"


def _load_run_detail(data: Dict[str, Any], task_id: str,
                     auth: Optional[Mapping[str, Any]] = None) -> None:
    if not task_id or data.get("error") or data.get("auth_error"):
        return
    auth = auth or tui_model.resolve_auth()
    quoted = urllib.parse.quote(str(task_id), safe="")
    payload, _err = _safe_get("/status/" + quoted, data, auth)
    if payload is not None:
        data["run_status"] = payload
    artefacts, _err = _safe_get("/run/" + quoted + "/artefacts", data, auth)
    if artefacts is not None:
        data["artefacts"] = artefacts


def _load_surface_details(data: Dict[str, Any], state: Mapping[str, Any],
                          force: bool = False) -> None:
    """Lazy per-surface reads; every failure is a named route state."""
    if not isinstance(data, dict) or data.get("error") or data.get("auth_error"):
        return
    ok, _reason, auth = _prepare_network()
    if not ok:
        return
    selected = int(state.get("selected") or 0)
    if selected == 2:
        if state.get("detail") == "source":
            rows = tui_model.source_rows(data, str(state.get("filter_text") or ""))
            index = max(0, min(int(state.get("row") or 0), max(0, len(rows) - 1)))
            if rows:
                source_id = str(rows[index].get("id") or "")
                detail = data.get("source_detail")
                if source_id and (force or not isinstance(detail, Mapping)
                                  or str(detail.get("id") or "") != source_id):
                    payload, _ = _safe_get(
                        "/sources/" + urllib.parse.quote(source_id, safe=""), data, auth)
                    if payload is not None:
                        data["source_detail"] = payload
                    patterns, _ = _safe_get(
                        "/sources/" + urllib.parse.quote(source_id, safe="")
                        + "/patterns?page_size=50", data, auth)
                    if patterns is not None:
                        data["source_patterns"] = patterns
                elif source_id and (force or not isinstance(data.get("source_patterns"), Mapping)
                                    or str(data.get("source_patterns", {}).get("source_id") or "")
                                    not in ("", source_id)):
                    patterns, _ = _safe_get(
                        "/sources/" + urllib.parse.quote(source_id, safe="")
                        + "/patterns?page_size=50", data, auth)
                    if patterns is not None:
                        data["source_patterns"] = patterns
    elif selected == 3:
        if force or not isinstance(data.get("review_history"), Mapping):
            payload, _ = _safe_get("/review/queue?status=history&page_size=100",
                                   data, auth)
            if payload is not None:
                data["review_history"] = payload
        if state.get("detail") == "review":
            rows = tui_model.review_rows(data, str(state.get("filter_text") or ""))
            index = max(0, min(int(state.get("row") or 0), max(0, len(rows) - 1)))
            if rows:
                item_id = str(rows[index].get("id") or rows[index].get("ref") or "")
                if item_id and (force or not isinstance(data.get("review_item"), Mapping)):
                    payload, _ = _safe_get(
                        "/review/" + urllib.parse.quote(item_id, safe=""), data, auth)
                    if payload is not None:
                        data["review_item"] = payload
    elif selected == 4:
        row = tui_model.selected_run(data, state)
        task_id = str((row or {}).get("task_id") or (row or {}).get("id") or "")
        if task_id:
            _load_run_detail(data, task_id, auth)
            membership = data.get("membership")
            if force or not isinstance(membership, Mapping) \
                    or str(membership.get("task_id") or "") != task_id:
                payload, _ = _safe_get(
                    "/membership/" + urllib.parse.quote(task_id, safe=""), data, auth)
                if payload is not None:
                    data["membership"] = payload
            if state.get("activity_tab") == "artefacts":
                existing = data.get("result")
                if force or not isinstance(existing, Mapping) \
                        or str(existing.get("task_id") or "") != task_id:
                    payload, _ = _safe_get(
                        "/result/" + urllib.parse.quote(task_id, safe=""), data, auth)
                    if payload is not None:
                        data["result"] = payload
    elif selected == 5:
        mapping = (
            ("quality_checks", "/quality/checks"),
            ("quality_invariants", "/quality/invariants"),
            ("quality_trend", "/quality/trend"),
            ("quality_blind_spots", "/quality/blind-spots"),
            ("quality_calibration", "/quality/calibration"),
            ("quality_ablation", "/quality/ablation"),
        )
        for key, path in mapping:
            if force or not isinstance(data.get(key), Mapping):
                payload, _ = _safe_get(path, data, auth)
                if payload is not None:
                    data[key] = payload
    elif selected == 6:
        for key, path in (("cost_pareto", "/cost/pareto"),
                          ("cost_budget", "/cost/budget")):
            if force or not isinstance(data.get(key), Mapping):
                payload, _ = _safe_get(path, data, auth)
                if payload is not None:
                    data[key] = payload
    elif selected == 7:
        if force or not isinstance(data.get("local_engines"), Mapping):
            payload, _ = _safe_get("/settings/providers/local-engines", data, auth)
            if payload is not None:
                data["local_engines"] = payload
    if selected != 4:
        active = tui_model.active_run(data)
        if active is not None:
            task_id = str(active.get("task_id") or active.get("id") or "")
            if task_id and (force or not isinstance(data.get("run_status"), Mapping)):
                payload, _ = _safe_get(
                    "/status/" + urllib.parse.quote(task_id, safe=""), data, auth)
                if payload is not None:
                    data["run_status"] = payload


def _write_guard(data: Mapping[str, Any]) -> str:
    if data.get("auth_error"):
        return "%s (writes disabled)" % data["auth_error"]
    info = data.get("error_info")
    if isinstance(info, Mapping) and info.get("kind") == "auth_required":
        return "auth_required: writes disabled until the bearer key is fixed and r refreshes"
    if not _is_loopback_base(cli.api_base()):
        return ("non_loopback_base: refusing to write off-loopback via %s"
                % cli.api_base())
    return ""


def _write_error(data: Dict[str, Any], exc: BaseException) -> str:
    auth = tui_model.resolve_auth()
    message = tui_model.error_message(exc, auth)
    info = tui_model.classify_error(exc)
    if info["kind"] == "auth_required":
        data["auth_error"] = message
    return message


def _submit_run(data: Dict[str, Any], state: Dict[str, Any]) -> str:
    guard = _write_guard(data)
    if guard:
        return guard
    if tui_model.permission_mode(state) == "read_only":
        return "denied: permission mode read_only; writes disabled"
    payload, refusal = tui_model.submission_gate(
        data, str(state.get("composer_text") or ""),
        str(state.get("composer_mode") or ""),
        str(state.get("composer_workspace") or ""),
        topology=str(state.get("composer_topology") or ""))
    if payload is None:
        return refusal
    try:
        response = cli.api_post("/run", payload)
    except SystemExit as exc:
        return _write_error(data, exc)
    task_id = str(response.get("task_id") or "")
    state["selected"] = 4
    state["view"] = 0
    state["row"] = 0
    state["detail"] = "run"
    state["selected_run_id"] = task_id
    state["selected_run_status"] = str(response.get("status") or "queued")
    state["composer_text"] = ""
    state["composer_confirm"] = False
    state["composer_open"] = False
    start_stream(task_id, data, state)
    return "Run %s %s; attached to 05 Runs." % (
        task_id or "—", response.get("status") or "queued")


def _stop_run(data: Dict[str, Any], task_id: str,
              state: Optional[Mapping[str, Any]] = None) -> str:
    guard = _write_guard(data)
    if guard:
        return guard
    if tui_model.permission_mode(state) == "read_only":
        return "denied: permission mode read_only; writes disabled"
    if not task_id:
        return "No run is selected to stop."
    try:
        response = cli.api_post("/stop/" + urllib.parse.quote(task_id, safe=""))
    except SystemExit as exc:
        return _write_error(data, exc)
    return "Stop %s: %s (was %s)." % (
        task_id, response.get("status") or "cancelled",
        response.get("was") or "—")


def _review_decision(stdscr: Any, data: Dict[str, Any],
                     state: Dict[str, Any]) -> str:
    guard = _write_guard(data)
    if guard:
        return guard
    if state is not None and tui_model.permission_mode(state) == "read_only":
        return "denied: permission mode read_only; writes disabled"
    rows = tui_model.review_rows(data, str(state.get("filter_text") or ""))
    if not rows:
        return "No pending review item is selected."
    index = max(0, min(int(state.get("row") or 0), len(rows) - 1))
    item = rows[index]
    item_id = str(item.get("id") or item.get("ref") or "")
    if not item_id:
        return "invalid_request: selected review item has no id"
    word = _prompt(stdscr, "Decision for %s (approve/reject/defer): " % item_id)
    if not word:
        return "Decision cancelled; nothing was written."
    action = word.strip().lower()
    if action not in ("approve", "reject", "defer", "approve-with-note"):
        return "invalid_request: decision word must be approve, reject or defer."
    reason = ""
    if action == "reject":
        reason = _prompt(stdscr, "Rejection reason (required): ")
        if not reason.strip():
            return "invalid_request: a rejection requires a reason"
    approved, refusal = _approve(
        stdscr, state, "review %s %s" % (action, item_id),
        "POST /review/%s/decision action=%s reason=%s version=%s" % (
            item_id, action, _render_redacted_preview(reason), item.get("version")),
        destructive=(action == "reject"))
    if not approved:
        return refusal or "Decision cancelled; nothing was written."
    payload: Dict[str, Any] = {"action": action, "reason": reason}
    if item.get("version") is not None:
        payload["version"] = item.get("version")
    try:
        response = cli.api_post(
            "/review/" + urllib.parse.quote(item_id, safe="") + "/decision",
            payload)
    except SystemExit as exc:
        return _write_error(data, exc)
    return "Review %s %s (status %s, receipt %s)." % (
        item_id, action, response.get("status") or "—",
        response.get("receipt") or "—")


def _source_delete(stdscr: Any, data: Dict[str, Any],
                   state: Dict[str, Any]) -> str:
    guard = _write_guard(data)
    if guard:
        return guard
    if state is not None and tui_model.permission_mode(state) == "read_only":
        return "denied: permission mode read_only; writes disabled"
    rows = tui_model.source_rows(data, str(state.get("filter_text") or ""))
    if not rows:
        return "No source is selected to delete."
    index = max(0, min(int(state.get("row") or 0), len(rows) - 1))
    source_id = str(rows[index].get("id") or "")
    if not source_id:
        return "invalid_request: selected source has no id"
    title = str(rows[index].get("title") or "")
    approved, refusal = _approve(
        stdscr, state, "delete source %s" % source_id,
        "DELETE /sources/%s (%s)" % (source_id, _render_redacted_preview(title, 80)),
        destructive=True)
    if not approved:
        return refusal or "Delete cancelled; nothing was written."
    try:
        cli.api_delete("/sources/" + urllib.parse.quote(source_id, safe=""))
    except SystemExit as exc:
        return _write_error(data, exc)
    return "Source %s deleted." % source_id


def _source_add(stdscr: Any, data: Dict[str, Any],
                state: Optional[Dict[str, Any]] = None) -> str:
    guard = _write_guard(data)
    if guard:
        return guard
    if state is not None and tui_model.permission_mode(state) == "read_only":
        return "denied: permission mode read_only; writes disabled"
    title = _prompt(stdscr, "Source title: ")
    if not title:
        return "Add cancelled; nothing was written."
    body = _prompt(stdscr, "Source text: ")
    if not body:
        return "Add cancelled; nothing was written."
    approved, refusal = _approve(
        stdscr, state, "add source text",
        "POST /sources/text title=%s body=%s (%d chars)" % (
            _render_redacted_preview(title, 80),
            _render_redacted_preview(body, 160), len(body)))
    if not approved:
        return refusal or "Add cancelled; nothing was written."
    try:
        response = cli.api_post("/sources/text", {"title": title, "body": body})
    except SystemExit as exc:
        return _write_error(data, exc)
    return "Source %s saved (%s)." % (
        response.get("id") or "—", response.get("status") or "saved")


def _source_add_links(stdscr: Any, data: Dict[str, Any],
                      state: Optional[Dict[str, Any]] = None) -> str:
    guard = _write_guard(data)
    if guard:
        return guard
    if state is not None and tui_model.permission_mode(state) == "read_only":
        return "denied: permission mode read_only; writes disabled"
    raw = _prompt(stdscr, "Link URL(s), comma or space separated: ")
    if not raw.strip():
        return "Add links cancelled; nothing was written."
    fetch = _prompt(stdscr, "Fetch page text now? [y/N]: ").strip().lower() == "y"
    payload, refusal = tui_model.link_payload(raw, fetch=fetch)
    if payload is None:
        return refusal
    approved, refusal = _approve(
        stdscr, state, "add %d source link(s)" % len(payload["urls"]),
        "POST /sources/links urls=%s fetch=%s" % (
            ", ".join(str(url) for url in payload["urls"]), "yes" if fetch else "no"))
    if not approved:
        return refusal or "Add links cancelled; nothing was written."
    try:
        response = cli.api_post("/sources/links", payload)
    except SystemExit as exc:
        return _write_error(data, exc)
    stored = response.get("stored") if isinstance(response, Mapping) else None
    rejected = response.get("rejected") if isinstance(response, Mapping) else None
    stored_count = len(stored) if isinstance(stored, list) else 0
    if isinstance(rejected, list) and rejected:
        reasons = "; ".join(
            str(row.get("reason") or "refused") for row in rejected[:2]
            if isinstance(row, Mapping))
        if stored_count:
            return "Links added: %d; refused: %d (%s)." % (
                stored_count, len(rejected), reasons)
        return "link refused: %s" % (reasons or "server rejected the URL")
    return "Link(s) added: %d%s." % (
        stored_count, " (duplicate)" if stored and isinstance(stored[0], Mapping)
        and stored[0].get("duplicate") else "")


def _source_upload_file(stdscr: Any, data: Dict[str, Any],
                        state: Optional[Dict[str, Any]] = None) -> str:
    guard = _write_guard(data)
    if guard:
        return guard
    if state is not None and tui_model.permission_mode(state) == "read_only":
        return "denied: permission mode read_only; writes disabled"
    raw = _prompt(stdscr, "Local file path to upload: ")
    if not raw.strip():
        return "Upload cancelled; nothing was written."
    path = Path(raw.strip()).expanduser()
    try:
        if not path.is_absolute():
            return "invalid_request: file path must be absolute"
        if not path.is_file():
            return "not_found: file not found: %s" % path
        size = path.stat().st_size
    except OSError as exc:
        return "not_found: %s" % exc
    if size > SOURCE_FILE_MAX_BYTES:
        return "invalid_request: file exceeds the 10MB upload limit"
    name = path.name or "upload"
    approved, refusal = _approve(
        stdscr, state, "upload file %s" % name,
        "POST /sources/files %s (%d bytes) from %s" % (
            _render_redacted_preview(name, 80), size, _render_redacted_preview(path, 200)))
    if not approved:
        return refusal or "Upload cancelled; nothing was written."
    try:
        content = path.read_bytes()
    except OSError as exc:
        return "not_found: cannot read %s (%s)" % (path, exc)
    try:
        response = cli.api_post_multipart(
            "/sources/files", fields={}, files=[("files", name, content)])
    except SystemExit as exc:
        return _write_error(data, exc)
    sources = response.get("sources") or response.get("items") or []
    first = sources[0] if isinstance(sources, list) and sources and isinstance(sources[0], Mapping) else {}
    first = first or response
    return "Uploaded %s -> source %s (%s%s)." % (
        name, first.get("id") or response.get("id") or "—",
        first.get("status") or response.get("status") or "stored",
        " · duplicate" if first.get("duplicate") else "")


def _source_promote_pattern(stdscr: Any, data: Dict[str, Any],
                            source_id: str, pattern_id: str,
                            state: Optional[Dict[str, Any]] = None) -> str:
    guard = _write_guard(data)
    if guard:
        return guard
    if state is not None and tui_model.permission_mode(state) == "read_only":
        return "denied: permission mode read_only; writes disabled"
    if not source_id or not pattern_id:
        return "No source pattern is selected to promote."
    approved, refusal = _approve(
        stdscr, state, "promote pattern %s" % pattern_id,
        "POST /sources/%s/patterns/%s/promote" % (source_id, pattern_id))
    if not approved:
        return refusal or "Pattern promote cancelled; nothing was written."
    path = "/sources/%s/patterns/%s/promote" % (
        urllib.parse.quote(source_id, safe=""),
        urllib.parse.quote(pattern_id, safe=""))
    try:
        response = cli.api_post(path, {})
    except SystemExit as exc:
        return _write_error(data, exc)
    return "Pattern %s promoted (%s)." % (
        pattern_id, response.get("state") or "promoted")


def _advisory_review(stdscr: Any, data: Dict[str, Any],
                     state: Mapping[str, Any]) -> str:
    guard = _write_guard(data)
    if guard:
        return guard
    if state is not None and tui_model.permission_mode(state) == "read_only":
        return "denied: permission mode read_only; writes disabled"
    task_id = ""
    if int(state.get("selected") or 0) == 3 and state.get("detail") == "review":
        detail = data.get("review_item")
        if isinstance(detail, Mapping) and detail.get("task_id"):
            task_id = str(detail.get("task_id"))
        else:
            review_rows = tui_model.review_rows(
                data, str(state.get("filter_text") or ""))
            if review_rows:
                index = max(0, min(int(state.get("row") or 0), len(review_rows) - 1))
                task_id = str(review_rows[index].get("task_id") or "")
    row = tui_model.selected_run(data, state) or tui_model.active_run(data)
    if not task_id and row is not None:
        task_id = str(row.get("task_id") or row.get("id") or "")
    if not task_id:
        return "result_unavailable: no run is selected for advisory review"
    auth = tui_model.resolve_auth()
    result = data.get("result")
    if not (isinstance(result, Mapping)
            and str(result.get("task_id") or "") == task_id):
        path = "/result/" + urllib.parse.quote(task_id, safe="")
        payload, error = _safe_get(path, data, auth)
        if payload is None:
            errors = data.get("route_errors") if isinstance(data.get("route_errors"), Mapping) else {}
            return "result_unavailable: %s" % (
                errors.get(path) or error or "result route not readable")
        data["result"] = payload
        result = payload
    selected, refusal = tui_model.advisory_artifact(result)
    if selected is None:
        return refusal
    default_id = str(selected.get("id") or "")
    requested = _prompt(stdscr, "Artifact id [%s]: " % default_id)
    artifact_id = requested.strip() if requested.strip() else default_id
    chosen, refusal = tui_model.advisory_artifact(result, artifact_id)
    if chosen is None:
        return refusal
    approved, refusal = _approve(
        stdscr, dict(state), "run advisory review %s/%s" % (task_id, artifact_id),
        "POST /result/%s/review artifact_id=%s (advisory only; artifact unchanged)"
        % (task_id, artifact_id))
    if not approved:
        return refusal or "Advisory review cancelled; nothing was written."
    try:
        response = cli.api_post(
            "/result/%s/review" % urllib.parse.quote(task_id, safe=""),
            {"artifact_id": artifact_id})
    except SystemExit as exc:
        return _write_error(data, exc)
    if not isinstance(response, Mapping):
        response = {"ok": False, "advisory": True, "unavailable": True,
                    "reason": "empty_response"}
    data["advisory_review"] = {
        "task_id": task_id, "artifact_id": artifact_id, "review": response}
    if response.get("unavailable"):
        return "advisory_unavailable: %s" % (
            response.get("reason") or "unavailable")
    review = response.get("review") if isinstance(response.get("review"), Mapping) else {}
    results = review.get("results") if isinstance(review.get("results"), list) else []
    word = _prompt(stdscr, "Decision acknowledge/dismiss (blank skips): ")
    if not word.strip():
        return ("Advisory review complete (%d result(s)%s); no decision recorded."
                % (len(results), "; no typed decision returned"
                   if not results else ""))
    decision = word.strip().lower()
    if decision not in ("acknowledge", "dismiss"):
        return "invalid_request: decision must be acknowledge or dismiss"
    approved, refusal = _approve(
        stdscr, dict(state), "record advisory %s for %s/%s" % (
            decision, task_id, artifact_id),
        "POST /result/%s/review/decision artifact_id=%s decision=%s "
        "(artifact unchanged)" % (task_id, artifact_id, decision))
    if not approved:
        return refusal or "Advisory review complete; decision cancelled; artifact unchanged."
    try:
        recorded = cli.api_post(
            "/result/%s/review/decision" % urllib.parse.quote(task_id, safe=""),
            {"artifact_id": artifact_id, "decision": decision})
    except SystemExit as exc:
        return _write_error(data, exc)
    data["advisory_review"]["decision"] = recorded
    if not isinstance(recorded, Mapping) or recorded.get("ok") is False:
        reason = (recorded.get("reason") if isinstance(recorded, Mapping)
                  else "request failed")
        return "advisory decision rejected: %s" % (reason or "unknown")
    return "Advisory decision %s recorded for %s (artifact unchanged)." % (
        decision, artifact_id)


def _local_engine_use(stdscr: Any, data: Dict[str, Any],
                      state: Optional[Dict[str, Any]] = None) -> str:
    guard = _write_guard(data)
    if guard:
        return guard
    if state is not None and tui_model.permission_mode(state) == "read_only":
        return "denied: permission mode read_only; writes disabled"
    report = data.get("local_engines")
    rows = []
    if isinstance(report, Mapping) and isinstance(report.get("engines"), list):
        rows = [row for row in report["engines"] if isinstance(row, Mapping)]
    engine = _prompt(stdscr, "Local engine (blank cancels): ")
    if not engine.strip():
        return "Local engine selection cancelled; nothing was written."
    name = tui_model.normalize_engine(engine)
    row = next((item for item in rows
                if tui_model.normalize_engine(item.get("engine")) == name), None)
    models = row.get("models") if isinstance(row, Mapping) and isinstance(row.get("models"), list) else []
    prompt = "Model%s: " % ((" [%s]" % ", ".join(str(m) for m in models[:3])) if models else "")
    model = _prompt(stdscr, prompt)
    if not model.strip():
        return "Local engine selection cancelled; nothing was written."
    payload, refusal = tui_model.local_engine_payload(report, engine, model)
    if payload is None:
        return refusal
    base = payload.get("base_url") or "server default"
    context = payload.get("context_window")
    approved, refusal = _approve(
        stdscr, state, "use local engine %s/%s" % (payload["engine"], payload["model"]),
        "POST /settings/providers/local-engines/use engine=%s model=%s base=%s "
        "context=%s" % (payload["engine"], payload["model"], base,
                        context if context is not None else "—"))
    if not approved:
        return refusal or "Local engine selection cancelled; nothing was written."
    try:
        response = cli.api_post(
            "/settings/providers/local-engines/use", payload)
    except SystemExit as exc:
        return _write_error(data, exc)
    active = response.get("active") if isinstance(response, Mapping) else {}
    active = active if isinstance(active, Mapping) else {}
    return "Local engine set to %s · %s (applies to %s)." % (
        active.get("engine") or payload["engine"],
        active.get("model") or payload["model"],
        response.get("applies_to") if isinstance(response, Mapping) else "next run")


def _edit_budget(stdscr: Any, data: Dict[str, Any],
                 state: Optional[Dict[str, Any]] = None) -> str:
    guard = _write_guard(data)
    if guard:
        return guard
    if state is not None and tui_model.permission_mode(state) == "read_only":
        return "denied: permission mode read_only; writes disabled"
    raw = _prompt(stdscr, "Budget USD (blank clears): ")
    value: Optional[float]
    if raw.strip() == "":
        value = None
    else:
        try:
            value = float(raw)
        except ValueError:
            return "invalid_request: usd must be a number"
        if value < 0:
            return "invalid_request: usd must be non-negative"
    approved, refusal = _approve(
        stdscr, state, "set cost budget",
        "POST /cost/budget usd=%s" % (
            _fmt_money(value) if value is not None else "—"))
    if not approved:
        return refusal or "Budget edit cancelled; nothing was written."
    try:
        cli.api_post("/cost/budget", {"usd": value})
    except SystemExit as exc:
        return _write_error(data, exc)
    return "Budget saved: %s." % (_fmt_money(value) if value is not None else "—")


def _fmt_money(value: Any) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "—"
    return "$%.4f" % float(value)


def _sse_put(out: Any, item: Any) -> None:
    """Queue one SSE item; a full queue drops the new item and counts it.

    The queue itself is transient; the model holds the bounded event ring. A
    drop here must be counted explicitly rather than silently evicting an
    older queued event, so the counter lives on the queue object until
    ``_drain_stream`` folds it into ``dropped_events``.
    """
    try:
        out.put_nowait(item)
    except _queue_mod.Full:
        try:
            out.dropped = int(getattr(out, "dropped", 0) or 0) + 1
        except Exception:
            pass


def _sse_reader(task_id: str, base: str, key: str, out: Any,
                stop_event: threading.Event) -> None:
    """Daemon SSE reader; pushes bounded events, never raises into the TUI."""
    base = base.rstrip("/")
    url = base + "/events/" + urllib.parse.quote(str(task_id), safe="")
    headers = {"Accept": "text/event-stream"}
    if key:
        headers["Authorization"] = "Bearer %s" % key

    def open_stream(extra: Optional[dict] = None) -> Any:
        request_headers = dict(headers)
        if extra:
            request_headers.update(extra)
        request = urllib.request.Request(url, headers=request_headers, method="GET")
        return urllib.request.urlopen(request, timeout=SSE_READ_TIMEOUT)

    try:
        try:
            response = open_stream()
        except urllib.error.HTTPError as exc:
            if exc.code != 401:
                raise
            origin = base.partition("/api/")[0]
            if not _is_loopback_base(origin):
                raise
            cookie = cli._loopback_session_cookie(force=True) \
                if hasattr(cli, "_loopback_session_cookie") else ""
            if not cookie:
                raise
            response = open_stream({"Cookie": cookie})
        with response as stream:
            while not stop_event.is_set():
                raw = stream.readline()
                if not raw:
                    break
                line = raw.decode("utf-8", "replace")
                payload = tui_model.parse_sse_data(line)
                if payload is None:
                    if "heartbeat" in line:
                        _sse_put(out, ("heartbeat", time.time()))
                    continue
                _sse_put(out, ("event", payload))
    except urllib.error.HTTPError as exc:
        _sse_put(out, ("unavailable", str(exc.code)))
    except (urllib.error.URLError, OSError, http.client.HTTPException, ValueError) as exc:
        _sse_put(out, ("unavailable", "service_unavailable" if "refused" in str(exc)
                        or "not running" in str(exc) else "error"))
    finally:
        _sse_put(out, ("ended", "ended"))


def start_stream(task_id: str, data: Dict[str, Any], state: Dict[str, Any]) -> None:
    if not task_id:
        return
    stop_stream(state)
    ok, reason, auth = _prepare_network()
    if not ok or data.get("auth_error"):
        state["stream_state"] = model_stream_word("unavailable")
        state["stream_message"] = reason or data.get("auth_error") or "auth_required"
        return
    out: Any = _queue_mod.Queue(maxsize=2000)
    stop_event = threading.Event()
    key = str(auth.get("key") or cli.api_key() or "")
    thread = threading.Thread(
        target=_sse_reader,
        args=(str(task_id), cli.api_base(), key, out, stop_event),
        name="adverge-tui-sse-%s" % str(task_id)[:12], daemon=True)
    if state.get("stream_task") != str(task_id):
        state["last_event_seq"] = -1
    state["stream_task"] = str(task_id)
    state["stream_queue"] = out
    state["stream_stop"] = stop_event
    state["stream_thread"] = thread
    state["stream_state"] = "connecting"
    state["stream_message"] = ""
    thread.start()


def stop_stream(state: Dict[str, Any]) -> None:
    stop_event = state.get("stream_stop")
    if isinstance(stop_event, threading.Event):
        stop_event.set()
    state["stream_queue"] = None
    state["stream_stop"] = None
    state["stream_thread"] = None
    state["stream_task"] = ""


def model_stream_word(reason: str) -> str:
    return tui_model.stream_end_word(reason)


def auto_reattach_stream(data: Dict[str, Any], state: Dict[str, Any],
                         runtime: Dict[str, Any], *, now: Optional[float] = None) -> bool:
    """Resume an active run's stream after startup or service reconnect."""
    if not isinstance(data, dict) or data.get("error") or data.get("auth_error"):
        return False
    if state.get("stream_state") in ("connecting", "streaming"):
        return False
    thread = state.get("stream_thread")
    if thread is not None and getattr(thread, "is_alive", lambda: False)():
        return False
    row = tui_model.selected_run(data, state)
    if row is None or not tui_model.status_facts(
            row.get("status"), data.get("contract")).get("active"):
        row = tui_model.active_run(data)
    if row is None:
        return False
    task_id = str(row.get("task_id") or row.get("id") or "")
    if not task_id:
        return False
    stamp = time.time() if now is None else float(now)
    if stamp < float(runtime.get("stream_retry_at") or 0.0):
        return False
    runtime["stream_retry_at"] = stamp + 2.0
    start_stream(task_id, data, state)
    return True


def _drain_stream(data: Dict[str, Any], state: Dict[str, Any]) -> bool:
    out = state.get("stream_queue")
    if out is None:
        return False
    changed = False
    queued_drops = int(getattr(out, "dropped", 0) or 0)
    if queued_drops:
        try:
            out.dropped = 0
        except Exception:
            pass
        state["dropped_events"] = int(state.get("dropped_events") or 0) + queued_drops
        changed = True
    while True:
        try:
            kind, payload = out.get_nowait()
        except _queue_mod.Empty:
            break
        if kind == "event":
            if isinstance(payload, dict):
                seq = payload.get("seq")
                last = int(state.get("last_event_seq", -1))
                if isinstance(seq, int) and seq <= last:
                    continue
                if isinstance(seq, int):
                    state["last_event_seq"] = seq
                events, dropped = tui_model.push_bounded(
                    state.get("events"), payload, tui_model.EVENT_RING_LIMIT)
                state["events"] = events
                state["dropped_events"] = int(state.get("dropped_events") or 0) + dropped
                message = str(payload.get("message") or payload.get("detail")
                              or payload.get("type") or "")
                if message:
                    trimmed_message, removed_chars = tui_model.trim_message(message)
                    if removed_chars:
                        state["trimmed_chars"] = int(
                            state.get("trimmed_chars") or 0) + removed_chars
                    logs, dropped_logs = tui_model.push_bounded(
                        state.get("log_lines"), trimmed_message,
                        tui_model.LOG_RING_LIMIT)
                    state["log_lines"] = logs
                changed = True
        elif kind == "dropped":
            state["dropped_events"] = int(state.get("dropped_events") or 0) + 1
            changed = True
        elif kind == "heartbeat":
            changed = True
        elif kind in ("ended", "unavailable"):
            if state.get("stream_task"):
                word = tui_model.stream_end_word(str(payload))
                # Once ended, the stream is not active; polling continues.
                state["stream_state"] = word
                state["stream_message"] = word
                state["stream_queue"] = None
                state["stream_task"] = ""
                state["stream_stop"] = None
                changed = True
    return changed


def _init_colors() -> Dict[str, int]:
    import curses

    pairs: Dict[str, int] = {}
    if not curses.has_colors():
        return pairs
    try:
        curses.start_color()
        try:
            curses.use_default_colors()
            background = -1
        except curses.error:
            background = curses.COLOR_BLACK
        mapping = (
            ("cyan", curses.COLOR_CYAN),
            ("ok", curses.COLOR_GREEN),
            ("warn", curses.COLOR_YELLOW),
            ("danger", curses.COLOR_RED),
            ("teal", curses.COLOR_CYAN),
        )
        for index, (name, foreground) in enumerate(mapping, 1):
            curses.init_pair(index, foreground, background)
            pairs[name] = curses.color_pair(index)
    except curses.error:
        return {}
    return pairs


def _conn_attr(pairs: Mapping[str, int], line: str) -> int:
    if "conn: auth_required" in line:
        return pairs.get("danger", 0) | 1
    if "conn: offline" in line:
        return pairs.get("warn", 0)
    if "conn: streaming" in line:
        return pairs.get("teal", 0)
    return pairs.get("ok", 0)


def _draw(stdscr: Any, data: Dict[str, Any], selected: int, view: int = 0,
          provider_selection: int = 0, message: str = "",
          ui: Optional[Mapping[str, Any]] = None,
          pairs: Optional[Mapping[str, int]] = None) -> None:
    import curses

    stdscr.erase()
    height, width = stdscr.getmaxyx()
    if width < MIN_TERMINAL_WIDTH or height < MIN_TERMINAL_HEIGHT:
        lines = render_resize_warning(width, height)
    else:
        lines = render_frame(data, width, height, selected, view,
                             provider_selection, message, ui)
    colors = pairs or {}
    for index, line in enumerate(lines[:height]):
        attr = 0
        if width >= MIN_TERMINAL_WIDTH and height >= MIN_TERMINAL_HEIGHT:
            if index == len(lines) - 1:
                attr = _conn_attr(colors, line)
            elif index == len(lines) - 2:
                attr = curses.A_DIM
            elif index == 0:
                attr = curses.A_BOLD
        try:
            if attr:
                stdscr.addnstr(index, 0, line, width - 1, attr)
            else:
                stdscr.addnstr(index, 0, line, width - 1)
        except curses.error:
            pass
    stdscr.refresh()


def run(interval: float = 5.0, fullscreen: bool = False,
        attention: bool = False) -> int:
    import curses

    ui: Dict[str, Any] = {
        "selected": 0, "view": 0, "provider_selection": 0, "row": 0,
        "pattern_row": 0,
        "filter_text": "", "filter_mode": False, "detail": "",
        "overlay": "", "palette_query": "", "palette_index": 0,
        "composer_text": "", "composer_mode": "", "composer_topology": "",
        "composer_workspace": "",
        "composer_open": False, "composer_confirm": False, "composer_focus": "task",
        "prompt_mode": False,
        "activity_tab": "trace", "follow": True, "quality_tab": "summary",
        "confirm": "", "confirm_task_id": "",
        "events": [], "dropped_events": 0, "last_event_seq": -1,
        "log_lines": [], "stream_state": "idle", "stream_message": "",
        "stream_task": "", "stream_queue": None, "stream_stop": None,
        "stream_thread": None, "drawer": False, "message": "",
        "selected_run_id": "", "selected_run_status": "",
        "permission_mode": "confirm", "permission_grants": [],
        "permission_always_grants": [], "approval": {},
        "overlay_scroll": 0, "transcript_scroll": 0, "trimmed_chars": 0,
        "fullscreen": bool(fullscreen), "attention": bool(attention),
        "session_id": "", "session_events": 0, "session_damaged": 0,
    }
    session_obj, saved_state, replay_events, replay_damaged = \
        tui_session.TuiSession.resume_or_create()
    ui["session_id"] = session_obj.session_id
    ui["session_events"] = len(replay_events)
    ui["session_damaged"] = replay_damaged
    for key in ("selected", "view", "detail", "row", "composer_history",
                "composer_mode", "composer_topology", "composer_workspace",
                "selected_run_id", "selected_run_status", "permission_mode",
                "permission_grants", "attention", "fullscreen",
                "activity_tab", "quality_tab", "follow", "drawer"):
        if key in saved_state and key in ui:
            ui[key] = saved_state[key]
    prompt_mode = bool(sys.stdin.isatty() and sys.stdout.isatty())
    ui["prompt_mode"] = prompt_mode
    ui["composer_open"] = prompt_mode
    if fullscreen:
        ui["fullscreen"] = True
    if attention:
        ui["attention"] = True
    ui["permission_always_grants"] = tui_session.load_always_grants()
    if replay_damaged:
        ui["message"] = ("Session resume: %d event(s) replayed, %d damaged "
                         "record(s) skipped." % (len(replay_events), replay_damaged))
    elif replay_events:
        ui["message"] = "Session resume: %d event(s) replayed." % len(replay_events)

    runtime: Dict[str, Any] = {
        "data": None, "at": 0.0, "auth_error": False, "backoff_until": 0.0,
        "session": session_obj, "error_count": 0,
        "screen_fullscreen": False, "terminal_notified": "",
        "stream_retry_at": 0.0,
    }
    quitting = {"flag": False}

    def journal(kind: str, **fields: Any) -> Dict[str, Any]:
        session = runtime.get("session")
        if not isinstance(session, tui_session.TuiSession):
            return {}
        try:
            return session.append(kind, **fields)
        except Exception:
            return {}

    def error_data(exc: SystemExit) -> Dict[str, Any]:
        auth = tui_model.resolve_auth()
        message = tui_model.error_message(exc, auth)
        info = tui_model.classify_error(exc)
        out: Dict[str, Any] = {
            "error": message, "error_info": info,
            "observability": {}, "health": {}, "queue": {}, "agents": {},
            "providers": {}, "routes": {}, "at": time.time(),
            "auth_source": auth.get("source") or "none",
            "route_base": cli.api_base(), "route_errors": {},
        }
        if info["kind"] == "auth_required":
            out["auth_error"] = message
        return out

    def refresh_data(force: bool = False) -> Dict[str, Any]:
        try:
            data = _fetch()
            runtime["auth_error"] = False
            runtime["backoff_until"] = 0.0
            runtime["error_count"] = 0
        except SystemExit as exc:
            data = error_data(exc)
            info = data.get("error_info") or {}
            runtime["auth_error"] = bool(data.get("auth_error"))
            runtime["error_count"] = int(runtime.get("error_count") or 0) + 1
            if info.get("kind") in ("queue_full", "rate_limited"):
                delay = max(float(interval), float(info.get("retry_after") or interval))
            elif info.get("kind") == "server_error":
                delay = max(float(interval) * 2.0, 10.0)
            else:
                delay = 0.0
            runtime["backoff_until"] = time.time() + min(delay, 60.0)
        if not data.get("error"):
            _load_surface_details(data, ui, force=force)
            rows = tui_model.run_rows(data)
            chosen = str(ui.get("selected_run_id") or "")
            for row in rows:
                if str(row.get("task_id") or row.get("id") or "") == chosen:
                    ui["selected_run_status"] = str(row.get("status") or "")
                    break
            else:
                if rows and not chosen:
                    ui["row"] = 0
                    ui["selected_run_id"] = str(rows[0].get("task_id")
                                                or rows[0].get("id") or "")
                    ui["selected_run_status"] = str(rows[0].get("status") or "")
        runtime["data"] = data
        runtime["at"] = time.time()
        return data

    def refresh_sanitize() -> None:
        data = runtime["data"]
        if not isinstance(data, dict):
            data = {}
            runtime["data"] = data
        data["sanitize"] = _fetch_sanitize()

    def loop(stdscr: Any) -> int:
        curses.curs_set(0)
        stdscr.nodelay(True)
        stdscr.keypad(True)
        pairs = _init_colors()
        renderer = primitives.DebouncedRenderer(min_interval=0.2)
        old_winch = None
        try:
            def on_resize(_signum: int, _frame: Any) -> None:
                ui["sigwinch"] = True

            old_winch = signal.getsignal(signal.SIGWINCH)
            signal.signal(signal.SIGWINCH, on_resize)
        except (ValueError, OSError, AttributeError):
            old_winch = None
        refresh_data(force=True)
        auto_reattach_stream(runtime["data"] or {}, ui, runtime)
        if ui.get("fullscreen"):
            runtime["screen_fullscreen"] = _set_fullscreen_screen(True)
        next_refresh = time.time() + max(1.0, float(interval))
        renderer.mark_dirty()
        pending_keys: List[Any] = []

        def next_key() -> Any:
            if pending_keys:
                return pending_keys.pop(0)
            try:
                return stdscr.getch()
            except curses.error:
                return -1
        last_state_fp = None
        last_state_save = 0.0
        try:
            while not quitting["flag"]:
                now = time.time()
                data = runtime["data"] or {}
                if ui.pop("sigwinch", False):
                    try:
                        if hasattr(curses, "is_term_resized") and \
                                curses.is_term_resized(*stdscr.getmaxyx()):
                            curses.resizeterm(*stdscr.getmaxyx())
                        stdscr.clearok(True)
                    except curses.error:
                        pass
                    renderer.mark_dirty()
                if _drain_stream(data, ui):
                    renderer.mark_dirty()
                auto_reattach_stream(data, ui, runtime)
                effective = tui_model.adaptive_poll_interval(
                    interval, active=tui_model.active_run(data) is not None,
                    error_count=int(runtime.get("error_count") or 0))
                if now >= next_refresh and not data.get("auth_error") \
                        and now >= float(runtime.get("backoff_until") or 0.0):
                    refresh_data(force=False)
                    data = runtime["data"] or {}
                    auto_reattach_stream(data, ui, runtime)
                    next_refresh = time.time() + effective
                    renderer.mark_dirty()
                # Opt-in attention when a selected/active run reaches a terminal word.
                if ui.get("attention"):
                    row = tui_model.selected_run(data, ui) or tui_model.active_run(data)
                    if row is not None:
                        task_id = str(row.get("task_id") or row.get("id") or "")
                        facts = tui_model.status_facts(row.get("status"), data.get("contract"))
                        if task_id and facts.get("terminal") \
                                and runtime.get("terminal_notified") != task_id:
                            runtime["terminal_notified"] = task_id
                            _emit_attention(ui, "done", "Run %s %s" % (
                                task_id, facts.get("state")))
                try:
                    height, width = stdscr.getmaxyx()
                except Exception:
                    height, width = 0, 0
                draw_key = (int(height), int(width), int(ui.get("selected") or 0),
                            int(ui.get("view") or 0), str(ui.get("overlay") or ""),
                            str(ui.get("message") or ""))
                if renderer.due(time.monotonic(), key=draw_key):
                    _draw(stdscr, data, int(ui.get("selected") or 0),
                          int(ui.get("view") or 0),
                          int(ui.get("provider_selection") or 0),
                          str(ui.get("message") or ""), ui, pairs)
                key = next_key()
                if key == 27:
                    # Detect bracketed paste (ESC[200~ ... ESC[201~) without
                    # stealing a normal Esc: peek and push back any next key.
                    peek = next_key()
                    if peek == ord("["):
                        seq_chars: List[str] = []
                        while len(seq_chars) < 8:
                            nxt = next_key()
                            if nxt == -1:
                                break
                            seq_chars.append(chr(nxt) if isinstance(nxt, int) else str(nxt))
                            if seq_chars[-1] == "~":
                                break
                        if "".join(seq_chars) == "200~":
                            chunks: List[str] = []
                            total = 0
                            marker = "\x1b[201~"
                            while total < 200000:
                                nxt = next_key()
                                if nxt == -1:
                                    break
                                chunk = chr(nxt) if isinstance(nxt, int) else str(nxt)
                                chunks.append(chunk)
                                total += len(chunk)
                                if "".join(chunks[-6:]).endswith(marker):
                                    break
                            pasted = "".join(chunks)
                            if pasted.endswith(marker):
                                pasted = pasted[:-len(marker)]
                            if pasted:
                                if int(ui.get("selected") or 0) != 1:
                                    ui["selected"] = 1
                                ui["composer_open"] = True
                                ui["composer_focus"] = "task"
                                ui["overlay"] = ""
                                tui_model.composer_paste(ui, pasted)
                                collapsed = str(ui.get("composer_text") or "") != pasted
                                ui["message"] = "Pasted %d chars%s." % (
                                    len(pasted),
                                    " (collapsed block; Ctrl-T expands)" if collapsed else "")
                                renderer.mark_dirty()
                        key = -1
                    else:
                        if peek != -1:
                            pending_keys.insert(0, peek)
                if key != -1:
                    if key == getattr(curses, "KEY_RESIZE", 410):
                        try:
                            if hasattr(curses, "resizeterm"):
                                height, width = stdscr.getmaxyx()
                                curses.resizeterm(height, width)
                            stdscr.clearok(True)
                        except curses.error:
                            pass
                        renderer.mark_dirty()
                    else:
                        renderer.mark_dirty()
                        ui["message"] = ""
                        data = runtime["data"] or {}
                        if int(ui.get("view") or 0) == 1:
                            # Provider overlay keys keep their original handlers.
                            action = tui_model.key_action(key, dict(
                                ui, selected=int(ui.get("selected") or 0)))
                            kind = action["action"]
                            if kind == "quit":
                                quitting["flag"] = True
                            elif kind == "toggle_providers":
                                ui["view"] = 0
                                ui["provider_selection"] = 0
                            elif kind == "refresh":
                                refresh_data(force=True)
                            elif kind == "provider_move":
                                records = _provider_rows(data)
                                pos = int(ui.get("provider_selection") or 0) + int(action["delta"])
                                ui["provider_selection"] = max(
                                    0, min(pos, max(0, len(records) - 1)))
                            elif kind == "provider":
                                records = _provider_rows(data)
                                pos = max(0, min(int(ui.get("provider_selection") or 0),
                                                 max(0, len(records) - 1)))
                                record_id = (str(records[pos].get("id"))
                                             if records and pos < len(records) else "")
                                op = action.get("op")
                                if op == "add":
                                    ui["message"] = _provider_add(stdscr, ui)
                                elif op == "key":
                                    ui["message"] = _provider_key(stdscr, record_id, ui)
                                elif op == "delete":
                                    ui["message"] = _provider_delete(stdscr, record_id, ui)
                                elif op == "fetch":
                                    ui["message"] = _provider_fetch(stdscr, record_id, ui)
                                elif op == "select":
                                    ui["message"] = _provider_selection(stdscr, record_id, ui)
                                elif op == "bind":
                                    ui["message"] = _provider_bind(stdscr, ui)
                                elif op == "unbind":
                                    ui["message"] = _provider_unbind(stdscr, ui)
                                journal("provider_write", op=str(op or ""),
                                        record_id=record_id,
                                        message=str(ui.get("message") or ""))
                                refresh_data(force=True)
                        else:
                            if int(ui.get("view") or 0) == 2:
                                # Sanitation keys stay scoped and read-only.
                                action = tui_model.key_action(key, dict(ui))
                                kind = action["action"]
                                if kind == "quit":
                                    quitting["flag"] = True
                                elif kind == "toggle_providers":
                                    ui["view"] = 1
                                    ui["provider_selection"] = 0
                                elif kind == "close_sanitize":
                                    ui["view"] = 0
                                    refresh_data(force=True)
                                elif kind == "refresh":
                                    if action.get("rescan_sanitize"):
                                        refresh_sanitize()
                                    refresh_data(force=True)
                                elif kind == "surface":
                                    ui["selected"] = int(action["surface"])
                                    ui["view"] = 0
                                    refresh_data(force=True)
                            else:
                                action = tui_model.update_state_for_key(ui, key, data)
                                kind = action["action"]
                                if int(ui.get("selected") or 0) == 1 \
                                        and not str(ui.get("composer_mode") or ""):
                                    ui["composer_mode"] = _default_mode(data)
                                if kind == "quit":
                                    quitting["flag"] = True
                                elif kind in ("surface", "open_sanitize",
                                              "toggle_providers", "open_context",
                                              "toggle_transcript", "cycle_permission",
                                              "toggle_fullscreen", "toggle_attention",
                                              "approval_decision", "session_replay",
                                              "session_fork", "session_rewind",
                                              "session_clear"):
                                    journal("action", action=kind,
                                            surface=int(ui.get("selected") or 0),
                                            view=int(ui.get("view") or 0),
                                            overlay=str(ui.get("overlay") or ""))
                                if kind == "refresh":
                                    refresh_data(force=True)
                                    if action.get("rescan_sanitize") or int(ui.get("view") or 0) == 2:
                                        refresh_sanitize()
                                    # Explicit refresh also retries an ended stream.
                                    if ui.get("stream_state") in ("stream ended", "stream unavailable"):
                                        row = tui_model.selected_run(data, ui) or tui_model.active_run(data)
                                        if row is not None:
                                            start_stream(str(row.get("task_id") or row.get("id") or ""),
                                                         data, ui)
                                elif kind == "open_sanitize":
                                    refresh_data(force=False)
                                    refresh_sanitize()
                                elif kind == "surface":
                                    if int(ui.get("selected") or 0) == 1 \
                                            and not str(ui.get("composer_mode") or ""):
                                        ui["composer_mode"] = _default_mode(data)
                                    refresh_data(force=False)
                                    _load_surface_details(runtime["data"] or {}, ui, force=True)
                                elif kind == "toggle_fullscreen":
                                    enabled = bool(ui.get("fullscreen"))
                                    runtime["screen_fullscreen"] = _set_fullscreen_screen(enabled)
                                    ui["message"] = "Fullscreen %s." % (
                                        "on" if enabled else "off")
                                elif kind == "cycle_permission":
                                    journal("permission_mode",
                                            mode=str(ui.get("permission_mode") or ""))
                                elif kind == "toggle_attention":
                                    journal("attention",
                                            enabled=bool(ui.get("attention")))
                                elif kind == "copy_transcript":
                                    ui["message"] = _copy_transcript(data, ui)
                                elif kind == "copy_selected":
                                    ui["message"] = _copy_selected(data, ui)
                                elif kind in ("session_replay", "session_fork",
                                              "session_rewind", "session_clear"):
                                    ui["message"] = _session_command(kind, runtime, ui)
                                    if kind == "session_fork":
                                        journal("session_forked",
                                                message=str(ui.get("message") or ""))
                                elif kind == "open_detail":
                                    _load_surface_details(data, ui, force=True)
                                elif kind == "move":
                                    if ui.get("detail") in ("source", "review"):
                                        _load_surface_details(data, ui, force=True)
                                elif kind in ("filter_char", "filter_backspace"):
                                    if ui.get("detail") in ("source", "review"):
                                        _load_surface_details(data, ui, force=True)
                                elif kind == "load_run_detail":
                                    _load_run_detail(data, str(action.get("task_id") or ""))
                                elif kind == "cycle_activity_tab":
                                    _load_surface_details(data, ui, force=False)
                                elif kind == "cycle_quality_tab":
                                    _load_surface_details(data, ui, force=False)
                                elif kind == "composer_submit":
                                    editor = tui_model.composer_editor(ui)
                                    task_text = editor.expanded_text()
                                    approved, refusal = _approve(
                                        stdscr, ui, "submit run",
                                        "POST /run task_description=<%d chars> mode=%s "
                                        "workspace=%s" % (
                                            len(task_text),
                                            ui.get("composer_mode") or "—",
                                            ui.get("composer_workspace") or "—"),
                                        destructive=False)
                                    if not approved:
                                        ui["message"] = (
                                            refusal or "Run submit cancelled; nothing was written.")
                                    else:
                                        ui["message"] = _submit_run(data, ui)
                                        journal("run_submit",
                                                task_id=str(ui.get("selected_run_id") or ""),
                                                mode=str(ui.get("composer_mode") or ""),
                                                message=str(ui.get("message") or ""))
                                        refresh_data(force=True)
                                        data = runtime["data"] or {}
                                        if ui.get("selected_run_id"):
                                            _load_run_detail(data, str(ui["selected_run_id"]))
                                elif kind == "stop_execute":
                                    ui["message"] = _stop_run(
                                        data, str(action.get("task_id") or ""), ui)
                                    journal("run_stop",
                                            task_id=str(action.get("task_id") or ""),
                                            message=str(ui.get("message") or ""))
                                    refresh_data(force=True)
                                    _load_surface_details(runtime["data"] or {}, ui, force=True)
                                elif kind == "review_decision":
                                    ui["message"] = _review_decision(stdscr, data, ui)
                                    journal("review_decision",
                                            message=str(ui.get("message") or ""))
                                    refresh_data(force=True)
                                elif kind == "source_delete":
                                    ui["message"] = _source_delete(stdscr, data, ui)
                                    journal("source_write", op="delete",
                                            message=str(ui.get("message") or ""))
                                    refresh_data(force=True)
                                elif kind == "source_add":
                                    ui["message"] = _source_add(stdscr, data, ui)
                                    journal("source_write", op="add_text",
                                            message=str(ui.get("message") or ""))
                                    refresh_data(force=True)
                                elif kind == "source_add_link":
                                    ui["message"] = _source_add_links(stdscr, data, ui)
                                    journal("source_write", op="add_links",
                                            message=str(ui.get("message") or ""))
                                    refresh_data(force=True)
                                elif kind == "source_upload_file":
                                    ui["message"] = _source_upload_file(stdscr, data, ui)
                                    journal("source_write", op="upload_file",
                                            message=str(ui.get("message") or ""))
                                    refresh_data(force=True)
                                elif kind == "promote_pattern":
                                    ui["message"] = _source_promote_pattern(
                                        stdscr, data, str(action.get("source_id") or ""),
                                        str(action.get("pattern_id") or ""), ui)
                                    journal("source_write", op="promote_pattern",
                                            message=str(ui.get("message") or ""))
                                    refresh_data(force=True)
                                    _load_surface_details(runtime["data"] or {}, ui, force=True)
                                elif kind == "advisory_review":
                                    ui["message"] = _advisory_review(stdscr, data, ui)
                                    journal("source_write", op="advisory_review",
                                            message=str(ui.get("message") or ""))
                                elif kind == "local_engine_use":
                                    ui["message"] = _local_engine_use(stdscr, data, ui)
                                    journal("local_engine_use",
                                            message=str(ui.get("message") or ""))
                                    refresh_data(force=True)
                                elif kind == "budget_edit":
                                    ui["message"] = _edit_budget(stdscr, data, ui)
                                    journal("budget_edit",
                                            message=str(ui.get("message") or ""))
                                    refresh_data(force=True)
                                elif kind == "reconnect_stream":
                                    row = tui_model.selected_run(data, ui) or tui_model.active_run(data)
                                    if row is None:
                                        ui["message"] = "No run selected to reconnect a stream."
                                    else:
                                        task_id = str(row.get("task_id") or row.get("id") or "")
                                        start_stream(task_id, data, ui)
                                        ui["message"] = "Reconnecting event stream for %s." % task_id
                state_session = runtime.get("session")
                if isinstance(state_session, tui_session.TuiSession):
                    fingerprint = tui_session.state_fingerprint(ui)
                    stamp = time.time()
                    if fingerprint != last_state_fp and stamp - last_state_save >= 0.25:
                        try:
                            state_session.save_state(ui)
                        except Exception:  # noqa: BLE001 - persistence must not kill TUI
                            pass
                        else:
                            last_state_fp = fingerprint
                            last_state_save = stamp
                time.sleep(0.05)
        finally:
            stop_stream(ui)
            session = runtime.get("session")
            if isinstance(session, tui_session.TuiSession):
                try:
                    session.save_state(ui)
                except Exception:
                    pass
            if runtime.get("screen_fullscreen"):
                _set_fullscreen_screen(False)
                runtime["screen_fullscreen"] = False
            try:
                if old_winch is not None:
                    signal.signal(signal.SIGWINCH, old_winch)
            except (ValueError, OSError):
                pass
            try:
                curses.curs_set(0)
            except curses.error:
                pass
        return 0

    try:
        return curses.wrapper(loop)
    except KeyboardInterrupt:
        # Ctrl-C is the documented way to quit the client. curses.wrapper has
        # already restored the terminal in its finally block; catching the
        # interrupt here keeps the exit clean instead of printing a traceback
        # and returning 2.
        return 0


def main(argv: Optional[List[str]] = None) -> int:
    # Keys live outside the checkout; load them once before any pane renders.
    from adverge.security import secrets_store
    secrets_store.load_env_file()
    parser = argparse.ArgumentParser(
        prog="adverge tui",
        description="Terminal console: observability plus provider routing")
    parser.add_argument("--once", action="store_true",
                        help="render one frame to stdout and exit")
    parser.add_argument("--interval", type=float, default=5.0,
                        help="refresh interval in seconds")
    parser.add_argument("--width", type=int, default=120)
    parser.add_argument("--height", type=int, default=40)
    parser.add_argument("--view", choices=["observability", "providers", "sanitize"],
                        default="observability",
                        help="the pane a non-interactive frame renders")
    parser.add_argument("--fullscreen", action="store_true",
                        help="start in fullscreen focus layout (alternate screen on a TTY)")
    parser.add_argument("--attention", action="store_true",
                        help="opt in to terminal bell/notification/activity cues")
    parser.add_argument("--strategy-task-dir", default=None, metavar="DIR",
                        help="show the read-only Strategy/Publication Co-Lead panel")
    parser.add_argument("--strategy-task-id", default=None, metavar="ID",
                        help="show the Strategy/Publication Co-Lead panel for a task id")
    args = parser.parse_args(argv)
    if args.strategy_task_dir or args.strategy_task_id:
        from adverge.pipeline.strategy_status import main as strategy_main
        status_args: List[str] = []
        if args.strategy_task_dir:
            status_args.extend(["--task-dir", str(args.strategy_task_dir)])
        if args.strategy_task_id:
            status_args.extend(["--task-id", str(args.strategy_task_id)])
        if not args.once:
            status_args.append("--tui")
        return strategy_main(status_args)
    if args.once or not sys.stdout.isatty():
        view = {"providers": 1, "sanitize": 2}.get(args.view, 0)
        return print_once(max(80, args.width), max(20, args.height), view)
    return run(args.interval, fullscreen=args.fullscreen, attention=args.attention)


if __name__ == "__main__":
    raise SystemExit(main())
