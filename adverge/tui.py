#!/usr/bin/env python3
"""PeerForge Adverge — read-only terminal console (Part 362 §362.15.3).

The console is the third rendering of the same facts the web/native shell and
the CLI read: ``GET /api/v3/observability``. It does not own a write, a
confirmation, or a status grammar of its own. It is a TUI because a terminal
operator wants the three panes — rail, focus, inspector — without a browser;
it is read-only because a write parity TUI is a separate Part, not a skin.

Keys:

    1..8       select a surface label in the rail (the projection is shared)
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
import sys
import time
from typing import Any, Dict, List, Optional

from . import cli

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


def _clip(value: Any, width: int) -> str:
    text = "" if value is None else str(value)
    if width <= 0:
        return ""
    if len(text) <= width:
        return text.ljust(width)
    if width <= 1:
        return text[:width]
    return (text[: width - 1] + "~").ljust(width)


def _fit(value: Any, width: int) -> str:
    text = "" if value is None else str(value)
    return text[:width].ljust(width)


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


def _fetch() -> Dict[str, Any]:
    """Read the same endpoints the web board reads. No local aggregation."""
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
    return {
        "observability": observability,
        "health": health,
        "queue": queue,
        "agents": agents,
        "providers": providers,
        "routes": routes,
        "at": time.time(),
        "error": None,
    }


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
        _fit("PEERFORGE v9.10 · OBSERVABILITY · %s" % _now(), width).rstrip(),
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
        _fit("connection  %s" % ("live" if health.get("status") else "—"), width).rstrip(),
        _fit("daemon      %s" % (health.get("status") or "—"), width).rstrip(),
        _fit("queue       %s/%s" % (
            cli._fmt_num(queue.get("depth")),
            cli._fmt_num(queue.get("max_depth"))), width).rstrip(),
        _fit("failed      %s" % cli._fmt_num(totals.get("failed")), width).rstrip(),
        _fit("interrupted %s" % cli._fmt_num(totals.get("interrupted")), width).rstrip(),
        "",
        "LATEST",
        _fit("updated     %s" % _now(), width).rstrip(),
        _fit("version     9.10", width).rstrip(),
        _fit("route       #/%s/%s" % (
            SURFACES[selected][1].lower(), DEFAULT_SUBS[selected]), width).rstrip(),
    ])
    return [line[:width].ljust(width) for line in lines]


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


def render_frame(data: Dict[str, Any], width: int = 120,
                 height: int = 40, selected: int = 0, view: int = 0,
                 provider_selection: int = 0, message: str = "") -> List[str]:
    """Return fixed-width lines. Pure; no terminal state."""
    width = max(MIN_FOCUS + RAIL + INSPECTOR, int(width))
    height = max(12, int(height))
    focus_width = width - RAIL - INSPECTOR - 2
    rail = _rail(data, selected)
    if view == 1:
        focus = _providers_focus(data, focus_width, height - 2, provider_selection)
        inspector = _providers_inspector(data, INSPECTOR - 2, provider_selection)
    elif view == 2:
        focus = _sanitation_focus(data, focus_width, height - 2)
        inspector = _sanitation_inspector(data, INSPECTOR - 2)
    else:
        focus = _focus(data, focus_width, height - 2)
        inspector = _inspector(data, INSPECTOR - 2, selected)
    rows: List[str] = []
    for index in range(height - 2):
        left = rail[index] if index < len(rail) else " " * RAIL
        middle = focus[index] if index < len(focus) else " " * focus_width
        right = inspector[index] if index < len(inspector) else " " * (INSPECTOR - 2)
        rows.append(left + "│" + middle + "│" + right)
    rows.append("-" * width)
    if message:
        rows.append(_fit(message, width).rstrip())
    if view == 1:
        footer = "a add   k key   f fetch   s select   d delete   b bind   u unbind   ↑↓ select   p close   q quit"
    elif view == 2:
        footer = "c close   r rescan   q quit   ·   read-only: no apply, no delete"
    else:
        footer = "1-8 surface   c sanitation (Sources)   p providers   r refresh   q quit"
    rows.append(_fit(footer, width).rstrip())
    return rows


def print_once(width: int = 120, height: int = 40, view: int = 0) -> int:
    try:
        data = _fetch()
    except SystemExit as exc:
        data = {"error": str(exc), "observability": {}, "health": {},
                "queue": {}, "agents": {}, "providers": {}, "routes": {}}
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


def _provider_add(stdscr: Any) -> str:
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
    try:
        response = cli.api_post("/settings/providers", payload)
    except SystemExit as exc:
        return str(exc)
    row = response.get("provider") or {}
    return "Provider %s saved (%s)." % (row.get("id"), row.get("key_state"))


def _provider_key(stdscr: Any, record_id: str) -> str:
    if not record_id:
        return "No record is selected."
    key = _prompt(stdscr, "API key for %s (hidden): " % record_id, secret=True)
    if not key:
        return "Key unchanged."
    try:
        cli.api_put("/settings/providers/" + record_id, {"api_key": key})
    except SystemExit as exc:
        return str(exc)
    return "Key stored for %s; it is not echoed." % record_id


def _provider_delete(stdscr: Any, record_id: str) -> str:
    if not record_id:
        return "No record is selected."
    answer = _prompt(stdscr, "Delete %s and unbind its harnesses? [y/N]: " % record_id)
    if answer.lower() != "y":
        return "Delete cancelled."
    try:
        cli.api_delete("/settings/providers/" + record_id + "?force=1")
    except SystemExit as exc:
        return str(exc)
    return "Provider %s deleted." % record_id


def _provider_fetch(stdscr: Any, record_id: str) -> str:
    """Fetch the selected record's model list and save it on the record.

    The web form keeps a fetched list as a draft until the record is saved; the
    TUI has no draft, so one key writes it (the same list the Routing model
    picker then offers). The default model is kept when the endpoint still
    publishes it, else the first row is used.
    """
    if not record_id:
        return "No record is selected."
    listed = cli.api_get("/settings/providers").get("providers") or []
    if not any(row.get("id") == record_id for row in listed):
        return "No record with id %s." % record_id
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


def _provider_selection(stdscr: Any, record_id: str) -> str:
    """Show, then optionally set, the curated and free subsets of one record.

    Both subsets name members of the record's one saved list; a name it does not
    save is refused by the service, not by a second parser here. A blank answer
    keeps a subset, so the two prompts can be answered independently.
    """
    if not record_id:
        return "No record is selected."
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
    try:
        response = cli.api_post("/settings/providers/" + record_id + "/selection",
                                payload)
    except SystemExit as exc:
        return str(exc)
    return "%s: curated %d · free %d saved." % (
        record_id, len(response.get("curated") or []), len(response.get("free") or []))


def _provider_bind(stdscr: Any) -> str:
    harness = _prompt(stdscr, "Harness id: ")
    if not harness:
        return "Bind cancelled."
    provider = _prompt(stdscr, "Provider record id: ")
    if not provider:
        return "Bind cancelled."
    model = _prompt(stdscr, "Model id: ")
    try:
        cli.api_put("/settings/mappings/" + harness, {
            "provider_id": provider, "model_id": model, "enabled": True})
    except SystemExit as exc:
        return str(exc)
    return "%s bound to %s%s." % (harness, provider,
                                  (" · " + model) if model else "")


def _provider_unbind(stdscr: Any) -> str:
    harness = _prompt(stdscr, "Harness id: ")
    if not harness:
        return "Unbind cancelled."
    try:
        cli.api_delete("/settings/mappings/" + harness)
    except SystemExit as exc:
        return str(exc)
    return "%s is back on its configured default." % harness


def _draw(stdscr: Any, data: Dict[str, Any], selected: int, view: int = 0,
          provider_selection: int = 0, message: str = "") -> None:
    import curses

    stdscr.erase()
    height, width = stdscr.getmaxyx()
    lines = render_frame(data, width, height, selected, view,
                         provider_selection, message)
    for index, line in enumerate(lines[:height]):
        try:
            stdscr.addnstr(index, 0, line, width - 1)
        except curses.error:
            pass
    stdscr.refresh()


def run(interval: float = 5.0) -> int:
    import curses

    selected = 0
    view = 0
    provider_selection = 0
    message = ""
    state: Dict[str, Any] = {"data": None, "at": 0.0}

    def refresh() -> Dict[str, Any]:
        try:
            state["data"] = _fetch()
        except SystemExit as exc:
            state["data"] = {"error": str(exc), "observability": {},
                             "health": {}, "queue": {}, "agents": {},
                             "providers": {}, "routes": {}}
        state["at"] = time.time()
        return state["data"]

    def refresh_sanitize() -> None:
        """Re-read the report on demand; the periodic refresh stays cheap."""
        if state["data"] is None:
            state["data"] = {}
        state["data"]["sanitize"] = _fetch_sanitize()

    def loop(stdscr: Any) -> int:
        nonlocal selected, view, provider_selection, message
        curses.curs_set(0)
        stdscr.nodelay(True)
        stdscr.keypad(True)
        refresh()
        while True:
            _draw(stdscr, state["data"] or {}, selected, view,
                  provider_selection, message)
            message = ""
            try:
                key = stdscr.getch()
            except curses.error:
                key = -1
            if key in (ord("q"), ord("Q")):
                return 0
            if key == 27:  # Escape closes a secondary view before quitting
                if view in (1, 2):
                    view = 0
                else:
                    return 0
            elif key in (ord("r"), ord("R")):
                refresh()
                if view == 2:
                    refresh_sanitize()
            elif key in (ord("c"), ord("C")) and view in (0, 2):
                if view == 2:
                    view = 0
                elif selected == SANITIZE_SURFACE:
                    view = 2
                    refresh()
                    refresh_sanitize()
                else:
                    message = "Select Sources (3), then c, for the sanitation check."
            elif key in (ord("p"), ord("P")):
                view = 0 if view == 1 else 1
                provider_selection = 0
            elif view == 1:
                records = _provider_rows(state["data"] or {})
                if key == curses.KEY_UP:
                    provider_selection = max(0, provider_selection - 1)
                elif key == curses.KEY_DOWN:
                    provider_selection = min(max(0, len(records) - 1),
                                             provider_selection + 1)
                elif key in (ord("a"), ord("A")):
                    message = _provider_add(stdscr)
                    refresh()
                elif key in (ord("k"), ord("K")):
                    record_id = (str(records[provider_selection].get("id"))
                                 if records and provider_selection < len(records) else "")
                    message = _provider_key(stdscr, record_id)
                    refresh()
                elif key in (ord("d"), ord("D")):
                    record_id = (str(records[provider_selection].get("id"))
                                 if records and provider_selection < len(records) else "")
                    message = _provider_delete(stdscr, record_id)
                    refresh()
                elif key in (ord("f"), ord("F")):
                    record_id = (str(records[provider_selection].get("id"))
                                 if records and provider_selection < len(records) else "")
                    message = _provider_fetch(stdscr, record_id)
                    refresh()
                elif key in (ord("s"), ord("S")):
                    record_id = (str(records[provider_selection].get("id"))
                                 if records and provider_selection < len(records) else "")
                    message = _provider_selection(stdscr, record_id)
                    refresh()
                elif key in (ord("b"), ord("B")):
                    message = _provider_bind(stdscr)
                    refresh()
                elif key in (ord("u"), ord("U")):
                    message = _provider_unbind(stdscr)
                    refresh()
            elif view == 2 and ord("1") <= key <= ord("8"):
                selected = key - ord("1")
                view = 0
            elif ord("1") <= key <= ord("8"):
                selected = key - ord("1")
            if time.time() - state["at"] >= max(1.0, float(interval)):
                refresh()
            time.sleep(0.05)

    return curses.wrapper(loop)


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
    args = parser.parse_args(argv)
    if args.once or not sys.stdout.isatty():
        view = {"providers": 1, "sanitize": 2}.get(args.view, 0)
        return print_once(max(80, args.width), max(20, args.height), view)
    return run(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
