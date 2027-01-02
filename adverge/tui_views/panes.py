"""Pure pane renderers for the coding operator TUI.

Every function returns fixed-width lines and never touches curses, the network
or the filesystem. Status words are always present beside any tint; missing
values render as ``—`` (or ``unknown``) with a reason, never as a fabricated
zero.
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from . import model
from . import primitives

SURFACES = (
    ("01", "Overview", "state · runs · next"),
    ("02", "Work", "compose · run · active"),
    ("03", "Sources", "library · add · patterns"),
    ("04", "Review", "queue · history · decisions"),
    ("05", "Runs", "table · detail · events"),
    ("06", "Quality", "checks · invariants · trend"),
    ("07", "Cost", "spend · budget · pareto"),
    ("08", "Settings", "providers · mappings · engines"),
)
DEFAULT_SUBS = ("home", "compose", "library", "queue", "runs",
                "invariants", "today", "appearance")
_FIT = model.fit_text
_CLIP = model.clip_text


def _missing(value: Any, reason: str = "") -> str:
    if value is None or value == "":
        return "—" + ((" (%s)" % reason) if reason else "")
    return str(value)


def _num(value: Any) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "—"
    return f"{int(value):,}" if float(value).is_integer() else str(value)


def _money(value: Any) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "—"
    return "$%.4f" % float(value)


def _duration(value: Any) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "—"
    seconds = float(value) / 1000.0 if value > 1000 else float(value)
    whole = int(seconds)
    if whole >= 3600:
        return "%d:%02d:%02d" % (whole // 3600, (whole % 3600) // 60, whole % 60)
    return "%02d:%02d" % (whole // 60, whole % 60)


def _stamp(value: Any) -> str:
    if isinstance(value, (int, float)):
        return time.strftime("%H:%M:%S", time.localtime(float(value)))
    text = str(value or "")
    if len(text) >= 19 and "T" in text:
        return text[11:19]
    return text[:8] if text else "—"


def _payload_rows(data: Mapping[str, Any], key: str, list_key: str) -> Optional[List[Dict[str, Any]]]:
    payload = data.get(key)
    if isinstance(payload, Mapping):
        rows = payload.get(list_key)
        if isinstance(rows, list):
            return [row for row in rows if isinstance(row, dict)]
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    return None


_ROUTE_PATHS = {
    "sources": ("/sources",),
    "review_queue": ("/review/queue",),
    "review_history": ("/review/queue",),
    "quality_summary": ("/quality/summary",),
    "quality_checks": ("/quality/checks",),
    "quality_invariants": ("/quality/invariants",),
    "quality_trend": ("/quality/trend",),
    "quality_blind_spots": ("/quality/blind-spots",),
    "quality_calibration": ("/quality/calibration",),
    "quality_ablation": ("/quality/ablation",),
    "cost_summary": ("/cost/summary",),
    "cost_pareto": ("/cost/pareto",),
    "cost_budget": ("/cost/budget",),
    "local_engines": ("/settings/providers/local-engines",),
    "runs": ("/runs",),
}


def _route_error(data: Mapping[str, Any], key: str) -> str:
    errors = data.get("route_errors")
    if not isinstance(errors, Mapping):
        return ""
    if errors.get(key):
        return str(errors[key])
    for path in _ROUTE_PATHS.get(key, ()):
        for recorded, message in errors.items():
            recorded_text = str(recorded)
            if recorded_text == path or recorded_text.startswith(path + "?"):
                return str(message)
    return ""


# ---------------------------------------------------------------- strips


def top_strip(data: Mapping[str, Any], width: int, state: Mapping[str, Any],
              selected: int, view: int) -> str:
    surface = SURFACES[max(0, min(selected, len(SURFACES) - 1))][1]
    if view == 1:
        sub = "providers"
    elif view == 2:
        sub = "sanitation"
    elif state.get("detail"):
        sub = str(state.get("detail"))
    elif selected == 1 and state.get("composer_open"):
        sub = "compose"
    elif selected == 4:
        sub = str(state.get("activity_tab") or "trace")
    elif selected == 5:
        sub = str(state.get("quality_tab") or "summary")
    else:
        sub = DEFAULT_SUBS[max(0, min(selected, len(DEFAULT_SUBS) - 1))]
    mode = str(state.get("composer_mode") or data.get("mode") or "")
    if not mode:
        modes = data.get("modes")
        rows = modes.get("modes") if isinstance(modes, Mapping) else None
        if isinstance(rows, Mapping) and rows:
            mode = str(next(iter(rows)))
        elif isinstance(rows, list) and rows:
            first = rows[0]
            mode = str(first.get("id") if isinstance(first, Mapping) else first)
    if not mode:
        mode = "—"
    queue = data.get("queue") if isinstance(data.get("queue"), Mapping) else {}
    queue_text = "%s/%s" % (_num(queue.get("depth")), _num(queue.get("max_depth")))
    routes = data.get("routes") if isinstance(data.get("routes"), Mapping) else {}
    statuses = routes.get("statuses") if isinstance(routes, Mapping) else None
    provider = "—"
    if isinstance(statuses, Mapping):
        for harness in sorted(statuses):
            row = statuses[harness]
            if isinstance(row, Mapping) and row.get("schedulable"):
                provider = "%s → %s" % (harness, row.get("provider_id") or "default")
                break
    base = str(data.get("route_base") or state.get("route_base") or "local API")
    updated = _stamp(data.get("at"))
    left = "◆ PeerForge v9.10  peerforge / %s · %s  MODE %s  QUEUE %s" % (
        surface.lower(), sub, mode, queue_text)
    right = "route: %s  provider: %s  updated %s" % (base, provider, updated)
    room = width - model.cell_width(left) - 2
    line = left + "  " + right if room >= model.cell_width(right) else left
    return _FIT(line, width).rstrip().ljust(width)


def bottom_strip(data: Mapping[str, Any], width: int, state: Mapping[str, Any]) -> str:
    row = model.selected_run(data, state) or model.active_run(data)
    runs_known = not data.get("error") and (
        isinstance(data.get("runs"), Mapping)
        or isinstance(data.get("tasks"), Mapping)
        or isinstance(data.get("observability"), Mapping))
    if row is not None:
        facts = model.status_facts(row.get("status"), data.get("contract"))
        run_word = facts["state"]
        if run_word == "unknown":
            run_word = "unknown (unrecognised status)"
        progress = row.get("progress") if isinstance(row.get("progress"), list) else None
        if progress:
            completed = sum(1 for node in progress
                            if isinstance(node, Mapping)
                            and str(node.get("status")).lower() == "completed")
            stage = "%d/%d" % (completed, len(progress))
        elif row.get("phases") is not None:
            stage = "%s/%s" % (_num(row.get("completed")), _num(row.get("phases")))
        else:
            stage = "—"
        elapsed = _duration(row.get("elapsed_ms") if row.get("elapsed_ms") is not None
                            else row.get("duration_ms"))
    else:
        run_word = "idle" if runs_known else "—"
        stage = "—"
        elapsed = "—"
    runtime = data.get("runtime")
    snap = runtime.get("runtime") if isinstance(runtime, Mapping) else None
    agents = "—"
    if isinstance(snap, Mapping) and isinstance(snap.get("units"), list):
        units = snap["units"]
        live = snap.get("live")
        agents = "%s/%s" % (_num(live), _num(len(units)))
    spend = "—"
    summary = data.get("cost_summary")
    if isinstance(summary, Mapping):
        for key in ("total_usd", "spend_usd", "usd"):
            if key in summary and summary.get(key) is not None:
                spend = _money(summary.get(key))
                break
    queue = data.get("queue") if isinstance(data.get("queue"), Mapping) else {}
    queue_text = "%s/%s" % (_num(queue.get("depth")), _num(queue.get("max_depth")))
    checks = "—"
    runs_payload = data.get("runs")
    runs_summary = runs_payload.get("summary") if isinstance(runs_payload, Mapping) else None
    if isinstance(runs_summary, Mapping) and isinstance(runs_summary.get("checks"), Mapping):
        c = runs_summary["checks"]
        total = c.get("total")
        passed = c.get("passed")
        if isinstance(total, (int, float)):
            failed = max(0, int(total) - int(passed or 0))
            checks = "%s ok%s" % (_num(passed), (" %d fail" % failed) if failed else "")
    elif isinstance(data.get("quality_summary"), Mapping):
        q = data["quality_summary"]
        total = q.get("verifications")
        failed = q.get("failed")
        if isinstance(total, (int, float)):
            checks = "%s ok%s" % (_num(max(0, int(total) - int(failed or 0))),
                                  (" %s fail" % _num(failed)) if failed else "")
    context = model.context_field_status(data)
    if context == "unknown":
        context_text = "context: unknown"
    elif "disabled" in context:
        context_text = "context: disabled"
    elif "enabled" in context:
        context_text = "context: enabled"
    else:
        context_text = "context: %s" % context
    if data.get("auth_error"):
        conn = "auth_required"
    elif data.get("error"):
        conn = "offline"
    elif state.get("stream_state") == "streaming":
        conn = "streaming"
    else:
        conn = "live"
    perm = model.permission_mode(state)
    full = "  FULLSCREEN" if state.get("fullscreen") else ""
    line = ("run: %s  stage: %s  agents: %s  elapsed: %s  spend: %s  queue: %s  "
            "checks: %s  %s  perm: %s%s  conn: %s" % (
                run_word, stage, agents, elapsed, spend, queue_text, checks,
                context_text, perm, full, conn))
    if model.cell_width(line) > width:
        # At 80-99 columns keep the cells an operator acts on; the inspector
        # drawer still names every cell's source route.
        compact = ("run: %s  stage: %s  spend: %s  queue: %s  context: %s  "
                   "perm: %s%s  conn: %s" % (
                       run_word, stage, spend, queue_text, context_text, perm,
                       full, conn))
        if model.cell_width(compact) > width:
            compact = "run: %s  queue: %s  context: %s  perm: %s  conn: %s" % (
                run_word, queue_text, context_text, perm, conn)
        if model.cell_width(compact) > width:
            compact = "run: %s  perm: %s  conn: %s  queue: %s" % (
                run_word, perm, conn, queue_text)
        line = compact
    return _FIT(line, width).rstrip().ljust(width)


def suggestion_line(data: Mapping[str, Any], state: Mapping[str, Any], width: int) -> List[str]:
    suggestion = model.next_suggestion(data)
    if suggestion is None:
        return []
    text = "NEXT STEP  %s  [Tab accept]  source: %s" % (
        suggestion["label"], suggestion["source"])
    return [_FIT(text, width).rstrip()]


# ------------------------------------------------------------- Work pane


def work_focus(data: Mapping[str, Any], width: int, height: int,
               state: Mapping[str, Any]) -> List[str]:
    lines: List[str] = [
        _FIT("WORK · COMPOSER" + (" · confirm" if state.get("composer_confirm") else ""),
             width).rstrip(),
        "-" * width,
    ]
    compaction = model.context_compaction(data, state)
    if compaction.get("notice"):
        notice = str(compaction["notice"])
        if "compaction summary written" in notice:
            rest = notice.replace("compaction summary written", "").strip(" ·;")
            notice = "compaction summary written" + ((" · " + rest) if rest else "")
        lines.append(_FIT("COMPACT  %s" % notice, width).rstrip())
    text = model.composer_visible_text(state)
    focus = str(state.get("composer_focus") or "task")
    marker = ">" if focus == "task" else " "
    expanded = " (paste expanded; Ctrl-T collapses)" if state.get("composer_tokens_expanded") else ""
    lines.append(_FIT("%s TASK  %s%s" % (
        marker, text or "type a task, or Tab accepts a suggestion", expanded),
        width).rstrip())
    mode = str(state.get("composer_mode") or "")
    ok, reason = model.composer_mode_available(data, mode)
    mode_marker = ">" if focus == "mode" else " "
    lines.append(_FIT("%s MODE  %s%s" % (
        mode_marker, mode or "—",
        "" if ok else "  [%s]" % reason), width).rstrip())
    topology = str(state.get("composer_topology") or "")
    topology_marker = ">" if focus == "topology" else " "
    lines.append(_FIT("%s TOPOLOGY  %s" % (
        topology_marker, topology or "config default (mesh for convergence)"),
        width).rstrip())
    workspace = str(state.get("composer_workspace") or "")
    ws_marker = ">" if focus == "workspace" else " "
    lines.append(_FIT("%s WORKSPACE  %s" % (ws_marker, workspace or "— (user default)"),
                      width).rstrip())
    lines.append(_FIT("Tab field/suggestion · Enter plan · Esc cancel · Ctrl-A/E/W/K/U/Y/Z · "
                      "Alt-B/F · Ctrl-T paste · Ctrl-K/ slash", width).rstrip())
    lines.append("")
    # Mode list measured from /modes.
    lines.append(_FIT("MODES  /api/v3/modes", width).rstrip())
    modes_payload = data.get("modes")
    modes_rows = modes_payload.get("modes") if isinstance(modes_payload, Mapping) else None
    names: List[str] = []
    if isinstance(modes_rows, Mapping):
        names = [str(name) for name in modes_rows]
    elif isinstance(modes_rows, list):
        names = [str(row.get("id") if isinstance(row, Mapping) else row)
                 for row in modes_rows]
    if not names:
        lines.append(_FIT("  — (/api/v3/modes reported no modes)", width).rstrip())
    else:
        for index, name in enumerate(names[:max(2, height // 6)]):
            mark = ">" if name == mode else " "
            lines.append(_FIT("  %s %s" % (mark, name), width).rstrip())
    lines.append("")
    lines.append(_FIT("AGENT PLAN  /api/v3/agent-plan", width).rstrip())
    plan_payload = data.get("agent_plan")
    plan_rows = []
    if isinstance(plan_payload, Mapping) and isinstance(plan_payload.get("modes"), list):
        plan_rows = [row for row in plan_payload["modes"]
                     if isinstance(row, Mapping) and str(row.get("mode")) == mode]
    plan = plan_rows[0] if plan_rows else None
    if plan is None:
        lines.append(_FIT("  — (no plan reported for %s)" % (mode or "mode"), width).rstrip())
    else:
        selected = ", ".join(str(x) for x in (plan.get("selected") or [])) or "—"
        lines.append(_FIT("  selected  %s" % selected, width).rstrip())
        lines.append(_FIT("  agents    %s..%s · preferred %s · fallback %s" % (
            _num(plan.get("min_agents")), _num(plan.get("max_agents")),
            plan.get("preferred") or "—",
            ", ".join(str(x) for x in (plan.get("fallback") or [])) or "—"),
            width).rstrip())
        calls = plan.get("expected_calls")
        cost = plan.get("expected_cost_usd")
        lines.append(_FIT("  expected  calls %s · cost %s" % (
            _missing(calls), _missing(cost)), width).rstrip())
        for warning in (plan.get("warnings") or [])[:2]:
            lines.append(_FIT("  warning   %s" % str(warning)[:max(8, width - 12)],
                              width).rstrip())
    workspace_payload = data.get("workspace")
    if isinstance(workspace_payload, Mapping):
        active = (workspace_payload.get("active_path")
                  or workspace_payload.get("design_workspace")
                  or workspace_payload.get("curated_root") or "—")
        lines.append(_FIT("  workspace %s" % active, width).rstrip())
    lines.append("")
    lines.append(_FIT("POST /api/v3/run payload", width).rstrip())
    payload_preview = {"task_description": text or "<required>", "mode": mode or "—"}
    if workspace:
        payload_preview["workspace"] = workspace
    import json as _json
    preview = _json.dumps(payload_preview, sort_keys=True)
    lines.append(_FIT("  %s" % preview, width).rstrip())
    if state.get("composer_confirm"):
        lines.append(_FIT("  CONFIRM  Press Enter again to dispatch; Esc cancels.", width).rstrip())
    lines.extend(suggestion_line(data, state, width))
    # Active run lock / selected run activity if any.
    active = model.active_run(data)
    if active is not None:
        lines.append(_FIT("ACTIVE RUN  %s · %s  (attach/follow in 05 Runs; new dispatch locked)" % (
            active.get("task_id") or active.get("id") or "—",
            model.status_word(active.get("status"))), width).rstrip())
    error = data.get("auth_error") or data.get("error")
    if error:
        lines.append(_FIT("STATE  %s" % str(error)[:max(10, width - 7)], width).rstrip())
    return [_FIT(line, width) for line in lines[:max(1, height)]]


# ---------------------------------------------------------- Sources pane


def sources_focus(data: Mapping[str, Any], width: int, height: int,
                  state: Mapping[str, Any]) -> List[str]:
    lines = [
        _FIT("SOURCES · LIBRARY", width).rstrip(),
        "-" * width,
    ]
    rows = _payload_rows(data, "sources", "items")
    query = str(state.get("filter_text") or "")
    if rows is None:
        reason = _route_error(data, "sources")
        lines.append(_FIT("No source list: — %s" % (reason or "route not read"), width).rstrip())
    else:
        rows = model.filtered_rows(rows, query, ("id", "title", "url", "status", "kind"))
        lines.append(_FIT("  #  ID            KIND    STATUS    CHARS TITLE", width).rstrip())
        roof = max(1, height - 8)
        for index, row in enumerate(rows[:roof]):
            marker = ">" if index == int(state.get("row") or 0) else " "
            lines.append(_FIT("%s %02d %-12s %-7s %-9s %-5s %s" % (
                marker, index + 1, str(row.get("id") or "—")[:12],
                str(row.get("kind") or "—")[:7],
                str(row.get("status") or "unknown")[:9],
                _num(row.get("chars", row.get("bytes"))),
                str(row.get("title") or row.get("url") or "—")),
                width).rstrip())
        if not rows:
            lines.append(_FIT("  No sources match." if query else
                              "  No sources in the library yet. Press a to add text.", width).rstrip())
        if len(rows) > roof:
            lines.append(_FIT("  … and %d more" % (len(rows) - roof), width).rstrip())
    lines.append("")
    sanitation_hint = "c  sanitation check (read-only scan)"
    lines.append(_FIT(sanitation_hint, width).rstrip())
    lines.append(_FIT("a text* · l link* · u upload file* · d delete* · Enter detail · / filter",
                      width).rstrip())
    if state.get("detail") == "source":
        detail = data.get("source_detail")
        visible_sources = (model.source_rows(data, str(state.get("filter_text") or ""))
                           if rows is not None else [])
        visible_source_id = ""
        if visible_sources:
            idx = max(0, min(int(state.get("row") or 0), len(visible_sources) - 1))
            visible_source_id = str(visible_sources[idx].get("id") or "")
        if isinstance(detail, Mapping) and visible_source_id and \
                str(detail.get("id") or "") != visible_source_id:
            detail = None
        lines.append("")
        lines.append(_FIT("SOURCE DETAIL", width).rstrip())
        if isinstance(detail, Mapping):
            for field in ("id", "title", "url", "kind", "status", "chars"):
                lines.append(_FIT("  %-8s %s" % (field, _missing(detail.get(field))),
                                  width).rstrip())
        else:
            lines.append(_FIT("  — (not loaded; press Enter on a source)", width).rstrip())
        patterns = data.get("source_patterns")
        if patterns is not None and detail is None:
            patterns = None
        if isinstance(patterns, Mapping):
            items = patterns.get("items")
            rows = [row for row in items if isinstance(row, Mapping)] \
                if isinstance(items, list) else []
            lines.append(_FIT("  patterns %s · Tab select · t promote selected pattern*" % (
                _num(len(rows))), width).rstrip())
            selected = int(state.get("pattern_row") or 0)
            if rows:
                selected %= len(rows)
            for index, row in enumerate(rows[:max(2, min(len(rows), 6))]):
                marker = ">" if index == selected else " "
                lines.append(_FIT("  %s %-24s %-10s %s" % (
                    marker, str(row.get("name") or row.get("id") or "—")[:24],
                    str(row.get("kind") or row.get("status") or "—")[:10],
                    str(row.get("evidence") or "")[:max(8, width - 49)]),
                    width).rstrip())
            if isinstance(patterns.get("note"), str):
                lines.append(_FIT("    %s" % patterns["note"][:max(8, width - 4)],
                                  width).rstrip())
        elif patterns is None and isinstance(detail, Mapping):
            lines.append(_FIT("  patterns — (not read)", width).rstrip())
    if state.get("confirm") == "source_delete":
        lines.append(_FIT("DELETE SOURCE %s? [y/N]" % state.get("confirm_source_id"),
                          width).rstrip())
    if state.get("confirm") == "source_add":
        lines.append(_FIT("ADD SOURCE TEXT? [y/N]", width).rstrip())
    if data.get("auth_error") or data.get("error"):
        lines.append(_FIT("STATE  %s" % str(data.get("auth_error") or data.get("error"))[:max(8, width - 7)],
                          width).rstrip())
    return [_FIT(line, width) for line in lines[:max(1, height)]]


# ----------------------------------------------------------- Review pane


def _review_items(data: Mapping[str, Any]) -> Optional[List[Dict[str, Any]]]:
    rows = _payload_rows(data, "review_queue", "items")
    if rows is None:
        rows = _payload_rows(data, "review", "items")
    return rows


def review_focus(data: Mapping[str, Any], width: int, height: int,
                 state: Mapping[str, Any]) -> List[str]:
    lines = [
        _FIT("REVIEW · QUEUE", width).rstrip(),
        "-" * width,
    ]
    rows = _review_items(data)
    query = str(state.get("filter_text") or "")
    if rows is None:
        reason = _route_error(data, "review_queue")
        lines.append(_FIT("Review queue unavailable: — %s" % (reason or "route not read"),
                          width).rstrip())
    else:
        rows = model.filtered_rows(rows, query, ("id", "ref", "title", "kind", "status", "task_id"))
        lines.append(_FIT("  #  ID                KIND     STATUS      TASK", width).rstrip())
        roof = max(1, height - 10)
        for index, row in enumerate(rows[:roof]):
            marker = ">" if index == int(state.get("row") or 0) else " "
            lines.append(_FIT("%s %02d %-17s %-8s %-11s %s" % (
                marker, index + 1,
                str(row.get("id") or row.get("ref") or "—")[:17],
                str(row.get("kind") or "—")[:8],
                str(row.get("status") or "pending")[:11],
                str(row.get("task_id") or "—")), width).rstrip())
        if not rows:
            lines.append(_FIT("  No pending review items." if not query else
                              "  No review items match the filter.", width).rstrip())
        history = _payload_rows(data, "review_history", "items")
        if history is None:
            history_line = "History: — (press r on Review to read history)"
        else:
            history_line = "History: %d item(s)" % len(history)
        lines.append(_FIT(history_line, width).rstrip())
        if rows and int(state.get("row") or 0) < len(rows):
            selected = rows[int(state.get("row") or 0)]
            lines.append("")
            lines.append(_FIT("SELECTED  %s" % (selected.get("id") or selected.get("ref") or "—"),
                              width).rstrip())
            for field in ("title", "kind", "status", "task_id", "reason"):
                value = selected.get(field)
                if value not in (None, ""):
                    lines.append(_FIT("  %-8s %s" % (field, str(value)[:max(8, width - 13)]),
                                      width).rstrip())
            if state.get("detail") == "review":
                detail = data.get("review_item")
                selected_item_id = str(selected.get("id") or selected.get("ref") or "")
                if isinstance(detail, Mapping) and selected_item_id and (
                        str(detail.get("id") or detail.get("ref") or "")
                        != selected_item_id):
                    detail = None
                lines.append(_FIT("  DETAIL (from /review/{id})", width).rstrip())
                if isinstance(detail, Mapping):
                    for field in ("version", "status", "task_id", "kind", "title"):
                        lines.append(_FIT("    %-8s %s" % (field, _missing(detail.get(field))),
                                          width).rstrip())
                else:
                    lines.append(_FIT("    — (not loaded)", width).rstrip())
                advisory = data.get("advisory_review")
                item_task = str(selected.get("task_id") or "")
                if isinstance(advisory, Mapping) and (
                        not item_task or str(advisory.get("task_id") or "") == item_task):
                    artifact = str(advisory.get("artifact_id") or "—")
                    decision = advisory.get("decision") if isinstance(
                        advisory.get("decision"), Mapping) else None
                    response = advisory.get("review") if isinstance(
                        advisory.get("review"), Mapping) else {}
                    if advisory.get("unavailable") or (
                            not decision and response.get("unavailable")):
                        lines.append(_FIT("    advisory %s unavailable: %s" % (
                            artifact, response.get("reason")
                            or advisory.get("reason") or "unknown"), width).rstrip())
                    elif decision:
                        recorded = decision.get("recorded") if isinstance(
                            decision.get("recorded"), Mapping) else decision
                        lines.append(_FIT("    advisory %s · decision %s" % (
                            artifact, recorded.get("decision")
                            or decision.get("decision") or "recorded"), width).rstrip())
                    else:
                        lines.append(_FIT("    advisory %s · advisory only" % artifact,
                                          width).rstrip())
    lines.append("")
    lines.append(_FIT("Enter detail · a decision* · v advisory result* · / filter",
                      width).rstrip())
    if data.get("auth_error") or data.get("error"):
        lines.append(_FIT("STATE  %s" % str(data.get("auth_error") or data.get("error"))[:max(8, width - 7)],
                          width).rstrip())
    return [_FIT(line, width) for line in lines[:max(1, height)]]


# ------------------------------------------------------------- Runs pane


def _activity_lines(data: Mapping[str, Any], width: int, height: int,
                    state: Mapping[str, Any]) -> List[str]:
    tab = str(state.get("activity_tab") or "trace")
    events = state.get("events")
    if not isinstance(events, list):
        events = data.get("events")
    if not isinstance(events, list):
        events = ((data.get("observability") or {}).get("events")
                  if isinstance(data.get("observability"), Mapping) else []) or []
    follow = "on" if state.get("follow", True) else "paused"
    dropped = int(state.get("dropped_events") or 0)
    stream = str(state.get("stream_state") or "idle")
    lines = [_FIT("ACTIVITY %s f:%s dropped %d stream:%s" % (
        tab, follow, dropped, stream), width).rstrip()]
    lines.append(_FIT("TABS [trace] agents log artefacts · f follow · Tab switch",
                      width).rstrip())
    room = max(1, height - len(lines) - 1)
    if tab == "agents":
        runtime = data.get("runtime")
        snap = runtime.get("runtime") if isinstance(runtime, Mapping) else None
        units = snap.get("units") if isinstance(snap, Mapping) else None
        if not isinstance(units, list) or not units:
            lines.append(_FIT("  No runtime units reported (— /api/v3/runtime/status).",
                              width).rstrip())
        else:
            if isinstance(runtime, Mapping) and runtime.get("task"):
                lines.append(_FIT("  runtime task %s" % runtime.get("task"), width).rstrip())
            for row in units[:max(1, room - 4)]:
                if not isinstance(row, Mapping):
                    continue
                lines.append(_FIT("  %-11s %-16s %-10s %s" % (
                    str(row.get("kind") or "unit")[:11],
                    str(row.get("id") or "—")[:16],
                    str(row.get("state") or "unknown")[:10],
                    str(row.get("label") or row.get("agent") or "")[:max(8, width - 44)]),
                    width).rstrip())
        membership = data.get("membership")
        if isinstance(membership, Mapping):
            members = membership.get("members")
            lines.append(_FIT("MEMBERSHIP observed:%s source:%s members:%s" % (
                "yes" if membership.get("observed") else "no",
                membership.get("source") or "—",
                _num(len(members)) if isinstance(members, list) else "—"),
                width).rstrip())
            if isinstance(members, list):
                for member in members[:max(1, room - len(lines) - 1)]:
                    if isinstance(member, Mapping):
                        lines.append(_FIT("  %-12s %-10s %s" % (
                            str(member.get("agent_id") or "—")[:12],
                            str(member.get("state") or "unknown")[:10],
                            str(member.get("axis") or "—")), width).rstrip())
        elif data.get("route_errors"):
            errors = data["route_errors"]
            if isinstance(errors, Mapping):
                for path, message in errors.items():
                    if str(path).startswith("/membership/"):
                        lines.append(_FIT("MEMBERSHIP — (%s)" % message, width).rstrip())
                        break
        return lines
    if tab == "log":
        log_lines = state.get("log_lines")
        if not isinstance(log_lines, list):
            log_lines = [str(event.get("message") or event) for event in events
                         if isinstance(event, Mapping)]
        if not log_lines:
            lines.append(_FIT("  — no log lines recorded yet.", width).rstrip())
        for line in log_lines[-room:]:
            lines.append(_FIT("  %s" % str(line)[:max(4, width - 4)], width).rstrip())
        return lines
    if tab == "artefacts":
        artefacts = data.get("artefacts")
        rows: List[Dict[str, Any]] = []
        if isinstance(artefacts, Mapping):
            files = artefacts.get("files")
            if isinstance(files, Mapping):
                for key in ("generated", "formal", "sources"):
                    for item in files.get(key) or []:
                        if isinstance(item, Mapping):
                            rows.append(dict(item, kind=item.get("kind") or key))
                        else:
                            rows.append({"path": str(item), "kind": key})
        obs_artefacts = ((data.get("observability") or {}).get("artefacts")
                         if isinstance(data.get("observability"), Mapping) else None)
        if not rows and isinstance(obs_artefacts, list):
            rows = [dict(row) for row in obs_artefacts if isinstance(row, dict)]
        if not rows:
            lines.append(_FIT("  — no file artefacts reported for this run.", width).rstrip())
        for row in rows[:max(1, room - 4)]:
            lines.append(_FIT("  %-10s %-8s %s" % (
                str(row.get("kind") or "—")[:10],
                _missing(row.get("bytes")), str(row.get("path") or row.get("id") or "—")),
                width).rstrip())
        selected_row = model.selected_run(data, state)
        selected_task = str((selected_row or {}).get("task_id")
                            or (selected_row or {}).get("id") or "")
        result = data.get("result")
        if isinstance(result, Mapping) and (
                not selected_task or not result.get("task_id")
                or str(result.get("task_id")) == selected_task):
            artifacts = result.get("artifacts")
            result_rows = [row for row in artifacts if isinstance(row, Mapping)] \
                if isinstance(artifacts, list) else []
            lines.append(_FIT("RESULT ARTIFACTS %s · v review (advisory)*" % (
                _num(len(result_rows))), width).rstrip())
            for row in result_rows[:max(1, room - len(lines) - 1)]:
                lines.append(_FIT("  %-14s %-10s %s" % (
                    str(row.get("id") or "—")[:14],
                    str(row.get("kind") or row.get("mime") or "—")[:10],
                    str(row.get("title") or row.get("caption") or "—")),
                    width).rstrip())
        else:
            errors = data.get("route_errors")
            reason = "route not read"
            if isinstance(errors, Mapping):
                for path, message in errors.items():
                    if str(path).startswith("/result/"):
                        reason = str(message)
                        break
            lines.append(_FIT("RESULT ARTIFACTS — (%s) · v review (advisory)*" % reason,
                              width).rstrip())
        advisory = data.get("advisory_review")
        if isinstance(advisory, Mapping):
            response = advisory.get("review") if isinstance(advisory.get("review"), Mapping) else {}
            decision = advisory.get("decision") if isinstance(advisory.get("decision"), Mapping) else None
            artifact = str(advisory.get("artifact_id") or "—")
            if advisory.get("unavailable") or (
                    not isinstance(advisory.get("decision"), Mapping)
                    and response.get("unavailable")):
                lines.append(_FIT("ADVISORY %s unavailable: %s" % (
                    artifact, response.get("reason") or advisory.get("reason") or "unknown"),
                    width).rstrip())
            elif isinstance(decision, Mapping):
                recorded = decision.get("recorded") if isinstance(decision.get("recorded"), Mapping) else decision
                lines.append(_FIT("ADVISORY %s · decision %s · advisory only" % (
                    artifact, recorded.get("decision") or decision.get("decision") or "recorded"),
                    width).rstrip())
            elif not isinstance(advisory.get("review"), Mapping) or not advisory.get("review"):
                lines.append(_FIT("ADVISORY %s · not reviewed" % artifact, width).rstrip())
            else:
                lines.append(_FIT("ADVISORY %s · advisory only" % artifact, width).rstrip())
        return lines
    # trace tab
    if not events:
        lines.append(_FIT("  — no recorded events yet.", width).rstrip())
    for event in events[-room:]:
        if not isinstance(event, Mapping):
            lines.append(_FIT("  %s" % str(event)[:max(4, width - 4)], width).rstrip())
            continue
        lines.append(_FIT("  %-8s %-5s %-16s %s" % (
            _stamp(event.get("at") or event.get("ts")),
            model.event_severity(event),
            str(event.get("kind") or event.get("type") or "—")[:16],
            str(event.get("message") or event.get("detail") or "")[:max(8, width - 38)]),
            width).rstrip())
    return lines


def runs_focus(data: Mapping[str, Any], width: int, height: int,
               state: Mapping[str, Any]) -> List[str]:
    lines = [
        _FIT("RUNS · TABLE · DETAIL · ACTIVITY", width).rstrip(),
        "-" * width,
    ]
    all_rows = model.run_rows(data)
    rows = model.filtered_rows(all_rows, str(state.get("filter_text") or ""),
                               ("task_id", "id", "mode", "status", "engine"))
    lines.append(_FIT("  #  RUN               MODE                STATUS     PHASE  COST", width).rstrip())
    list_room = max(2, min(len(rows) or 1, max(2, height // 3)))
    if not rows:
        payload = data.get("runs")
        reason = _route_error(data, "runs")
        if payload is None:
            lines.append(_FIT("  No runs table: — %s" % (reason or "route not read"), width).rstrip())
        elif str(state.get("filter_text") or "").strip():
            lines.append(_FIT("  No runs match the filter.", width).rstrip())
        else:
            lines.append(_FIT("  No runs recorded yet. Press 2 Work to compose a task.", width).rstrip())
    for index, row in enumerate(rows[:list_room]):
        marker = ">" if index == int(state.get("row") or 0) else " "
        progress = row.get("progress")
        if isinstance(progress, list) and progress:
            done = sum(1 for node in progress if isinstance(node, Mapping)
                       and str(node.get("status")).lower() == "completed")
            phase = "%d/%d" % (done, len(progress))
        elif row.get("phases") is not None:
            phase = "%s/%s" % (_num(row.get("completed")), _num(row.get("phases")))
        else:
            phase = "—"
        lines.append(_FIT("%s %02d %-17s %-19s %-10s %-6s %s" % (
            marker, index + 1,
            str(row.get("task_id") or row.get("id") or "—")[:17],
            str(row.get("mode") or "—")[:19],
            model.status_word(row.get("status"), data.get("contract"))[:10],
            phase, _money(row.get("cost_usd"))), width).rstrip())
    if len(rows) > list_room:
        lines.append(_FIT("  … %d more (use / filter)" % (len(rows) - list_room), width).rstrip())
    selected = model.selected_run(data, state)
    lines.append("")
    if selected is not None:
        task_id = str(selected.get("task_id") or selected.get("id") or "—")
        status = model.status_word(selected.get("status"), data.get("contract"))
        facts = model.status_facts(selected.get("status"), data.get("contract"))
        lines.append(_FIT("SELECTED  %s  status %s" % (task_id, status),
                          width).rstrip())
        lines.append(_FIT("  terminal:%s cancellable:%s observed:%s" % (
            "yes" if facts.get("terminal") else "no",
            "yes" if facts.get("cancellable") else "no",
            selected.get("status") or status), width).rstrip())
        status_payload = data.get("run_status")
        if isinstance(status_payload, Mapping) and (
                not status_payload.get("task_id")
                or str(status_payload.get("task_id")) == task_id):
            lines.append(_FIT("  contract /api/v3/status: %s · %s" % (
                status_payload.get("task_id") or task_id,
                _missing(status_payload.get("status"))), width).rstrip())
        contract = data.get("contract")
        if isinstance(contract, Mapping):
            lines.append(_FIT("  contract %s · states %d" % (
                contract.get("schema") or "—",
                len(contract.get("states") or {})), width).rstrip())
        mode_name = str(selected.get("mode") or "")
        phase_text = model.mode_phase_text(data, mode_name)
        if phase_text:
            lines.append(_FIT("  %s" % phase_text, width).rstrip())
        tree_view = model.task_tree_view(data, state, selected)
        if tree_view is not None:
            tree = tree_view.get("tree") or {}
            lines.append(_FIT("  TASK TREE lane  mode=%s" % (
                tree_view.get("mode") or mode_name or "swarm_tasktree"), width).rstrip())
            if not tree_view.get("reported"):
                lines.append(_FIT("    task tree: not reported for this run", width).rstrip())
            else:
                progress = tree.get("progress") if isinstance(tree.get("progress"), Mapping) else {}
                helpers = tree_view.get("helpers") or []
                lines.append(_FIT("    root:%s lead:%s helpers:%s" % (
                    tree.get("root") or "—",
                    tree_view.get("lead") or tree.get("lead") or "—",
                    ",".join(helpers) or "—"), width).rstrip())
                lines.append(_FIT("    landed:%s/%s ready:%s max_depth:%s%s" % (
                    progress.get("landed", "—"), progress.get("total", "—"),
                    progress.get("ready", "—"), progress.get("max_depth", "—"),
                    " (source: coordination)" if tree.get("source") == "coordination" else ""),
                    width).rstrip())
        lines.append(_FIT("  %s" % model.activity_indicator(data, state), width).rstrip())
        membership = data.get("membership")
        if isinstance(membership, Mapping) and (
                not membership.get("task_id")
                or str(membership.get("task_id")) == task_id):
            members = membership.get("members") if isinstance(membership.get("members"), list) else []
            lines.append(_FIT("  membership %s member(s) · source %s · observed %s" % (
                _num(len(members)), membership.get("source") or "—",
                "yes" if membership.get("observed") else "no"), width).rstrip())
        if facts.get("terminal"):
            lines.append(_FIT("  terminal: inspect 04 Review / artefacts · no pause/continue",
                              width).rstrip())
        elif facts.get("cancellable"):
            lines.append(_FIT("  active: press S to stop after confirmation (no local signal)",
                              width).rstrip())
    else:
        lines.append(_FIT("SELECTED  — (no run selected)", width).rstrip())
    if state.get("confirm") == "stop":
        lines.append(_FIT("STOP RUN %s? [y/N]  POST /api/v3/stop/{task_id}" % state.get("confirm_task_id"),
                          width).rstrip())
    stream_message = state.get("stream_message")
    if stream_message:
        lines.append(_FIT("STREAM  %s (polling /runtime/status + /status/{id} + /run-contract)"
                          % stream_message, width).rstrip())
    compaction = model.context_compaction(data, state)
    if compaction.get("notice"):
        lines.append(_FIT("COMPACT  %s" % compaction["notice"], width).rstrip())
    lines.append("")
    remaining = max(2, height - len(lines))
    lines.extend(_activity_lines(data, width, remaining, state))
    return [_FIT(line, width) for line in lines[:max(1, height)]]


# ------------------------------------------------------------ Quality pane


def _quality_detail(data: Mapping[str, Any], tab: str, width: int,
                    height: int) -> List[str]:
    lines: List[str] = []
    if tab == "summary":
        summary = data.get("quality_summary")
        if not isinstance(summary, Mapping):
            return [_FIT("  — (/api/v3/quality/summary not read: %s)" %
                         (_route_error(data, "quality_summary") or "no payload"),
                         width).rstrip()]
        lines.append(_FIT("  verifications %s · failed %s" % (
            _num(summary.get("verifications")), _num(summary.get("failed"))),
            width).rstrip())
        lenses = summary.get("lenses")
        if isinstance(lenses, Mapping) and lenses:
            lines.append(_FIT("  lenses %s" % ", ".join(
                "%s=%s" % (k, _num(v)) for k, v in sorted(lenses.items())), width).rstrip())
        else:
            lines.append(_FIT("  lenses — (none reported)", width).rstrip())
        lines.append(_FIT("  Tab switches drill-down: checks · invariants · trend · "
                          "blind-spots · calibration · ablation", width).rstrip())
        return lines
    key = {
        "checks": "quality_checks",
        "invariants": "quality_invariants",
        "trend": "quality_trend",
        "blind-spots": "quality_blind_spots",
        "calibration": "quality_calibration",
        "ablation": "quality_ablation",
    }.get(tab, "quality_checks")
    payload = data.get(key)
    if not isinstance(payload, Mapping):
        return [_FIT("  — (%s not read: %s)" % (key, _route_error(data, key) or "no payload"),
                     width).rstrip()]
    room = max(1, height)
    if tab == "checks":
        rows = payload.get("checks")
        if not isinstance(rows, list):
            return [_FIT("  — (checks list missing)", width).rstrip()]
        for row in rows[:room]:
            if isinstance(row, Mapping):
                lines.append(_FIT("  %-7s %-22s %s" % (
                    str(row.get("status") or "unknown")[:7],
                    str(row.get("id") or row.get("check") or "—")[:22],
                    str(row.get("detail") or row.get("reason") or "—")[:max(8, width - 33)]),
                    width).rstrip())
        if not rows:
            lines.append(_FIT("  No checks measured.", width).rstrip())
        return lines
    if tab == "invariants":
        rows = payload.get("invariants")
        if not isinstance(rows, list):
            return [_FIT("  — (invariants list missing)", width).rstrip()]
        for row in rows[:room]:
            if isinstance(row, Mapping):
                lines.append(_FIT("  %-5s %-18s %s" % (
                    str(row.get("status") or "unknown")[:5],
                    str(row.get("id") or "—")[:18],
                    str(row.get("statement") or row.get("detail") or "")[:max(8, width - 27)]),
                    width).rstrip())
        return lines
    if tab == "trend":
        series = payload.get("series")
        summary = payload.get("summary") if isinstance(payload.get("summary"), Mapping) else {}
        lines.append(_FIT("  runs %s · checks %s · passed %s · failed %s · rate %s" % (
            _num(summary.get("runs")), _num(summary.get("checks")),
            _num(summary.get("passed")), _num(summary.get("failed")),
            _missing(summary.get("rate"))), width).rstrip())
        if isinstance(series, list):
            for row in series[-max(1, room - 1):]:
                if isinstance(row, Mapping):
                    lines.append(_FIT("  %-18s %-4s %s/%s rate %s" % (
                        str(row.get("task_id") or "—")[:18],
                        str(row.get("status") or "—")[:4],
                        _num(row.get("passed")), _num(row.get("total")),
                        _missing(row.get("rate"))), width).rstrip())
        return lines
    # blind-spots / calibration / ablation share {items, observed, note}
    items = payload.get("items")
    lines.append(_FIT("  observed: %s" % ("yes" if payload.get("observed") else "no"),
                      width).rstrip())
    if payload.get("note"):
        lines.append(_FIT("  note: %s" % str(payload.get("note"))[:max(8, width - 8)],
                          width).rstrip())
    if isinstance(items, list):
        for row in items[:max(1, room - 2)]:
            lines.append(_FIT("  %s" % (str(row.get("label") or row.get("id") or row)
                                        if isinstance(row, Mapping) else str(row))[:max(4, width - 4)],
                              width).rstrip())
    if not items:
        lines.append(_FIT("  — (no items reported)", width).rstrip())
    return lines


def quality_focus(data: Mapping[str, Any], width: int, height: int,
                  state: Mapping[str, Any]) -> List[str]:
    tab = str(state.get("quality_tab") or "summary")
    lines = [
        _FIT("QUALITY · CHECKS · INVARIANTS · TREND  [%s]" % tab, width).rstrip(),
        "-" * width,
        _FIT("TABS  summary checks invariants trend blind-spots calibration ablation  ·  Tab",
             width).rstrip(),
    ]
    lines.extend(_quality_detail(data, tab, width, max(1, height - len(lines))))
    lines.append(_FIT("Read-only: /api/v3/quality/{summary,checks,invariants,trend,"
                      "blind-spots,calibration,ablation}", width).rstrip())
    return [_FIT(line, width) for line in lines[:max(1, height)]]


# --------------------------------------------------------------- Cost pane


def cost_focus(data: Mapping[str, Any], width: int, height: int,
               state: Mapping[str, Any]) -> List[str]:
    lines = [
        _FIT("COST · SPEND · BUDGET · PARETO", width).rstrip(),
        "-" * width,
    ]
    summary = data.get("cost_summary")
    if not isinstance(summary, Mapping):
        lines.append(_FIT("Spend summary unavailable: — %s" % (
            _route_error(data, "cost_summary") or "route not read"), width).rstrip())
    else:
        total = summary.get("total_usd", summary.get("spend_usd"))
        lines.append(_FIT("  spend      %s   runs %s   window %s" % (
            _money(total), _num(summary.get("runs")), _missing(summary.get("window"))),
            width).rstrip())
        tokens = summary.get("tokens") if isinstance(summary.get("tokens"), Mapping) else {}
        lines.append(_FIT("  tokens     in %s · out %s · total %s" % (
            _num(tokens.get("input")), _num(tokens.get("output")),
            _num(tokens.get("total", summary.get("total_tokens")))), width).rstrip())
        modes = summary.get("modes")
        if isinstance(modes, list):
            for row in modes[:max(2, height // 5)]:
                if isinstance(row, Mapping):
                    lines.append(_FIT("  mode       %-20s runs %s spend %s" % (
                        str(row.get("mode") or "—")[:20], _num(row.get("runs")),
                        _money(row.get("cost_usd"))), width).rstrip())
    budget = data.get("cost_budget")
    budget_usd = budget.get("usd") if isinstance(budget, Mapping) else None
    lines.append(_FIT("  budget     %s   (b edits through POST /cost/budget with confirmation)" % (
        _money(budget_usd) if budget_usd is not None else "—"), width).rstrip())
    if state.get("confirm") == "budget":
        lines.append(_FIT("SET BUDGET %s? [y/N]" % state.get("confirm_budget_usd"),
                          width).rstrip())
    lines.append("")
    pareto = data.get("cost_pareto")
    lines.append(_FIT("PARETO  /api/v3/cost/pareto", width).rstrip())
    if not isinstance(pareto, Mapping):
        lines.append(_FIT("  — (%s)" % (_route_error(data, "cost_pareto") or "not read"),
                          width).rstrip())
    else:
        points = pareto.get("points")
        if not isinstance(points, list) or not points:
            lines.append(_FIT("  — (no points reported)", width).rstrip())
        else:
            for point in points[:max(2, height - len(lines) - 9)]:
                if isinstance(point, Mapping):
                    lines.append(_FIT("  %-16s %-14s cost %s quality %s" % (
                        str(point.get("id") or "—")[:16],
                        str(point.get("label") or "—")[:14],
                        _money(point.get("cost_usd")),
                        _missing(point.get("quality"))), width).rstrip())
    if data.get("auth_error") or data.get("error"):
        lines.append(_FIT("STATE  %s" % str(data.get("auth_error") or data.get("error"))[:max(8, width - 7)],
                          width).rstrip())
    return [_FIT(line, width) for line in lines[:max(1, height)]]


# ----------------------------------------------------------- Settings pane


def settings_focus(data: Mapping[str, Any], width: int, height: int,
                   state: Mapping[str, Any]) -> List[str]:
    lines = [
        _FIT("SETTINGS · PROVIDERS · MAPPINGS · ENGINES", width).rstrip(),
        "-" * width,
    ]
    records = (data.get("providers") or {}).get("providers") \
        if isinstance(data.get("providers"), Mapping) else None
    routes = (data.get("routes") or {}).get("statuses") \
        if isinstance(data.get("routes"), Mapping) else None
    lines.append(_FIT("PROVIDERS  /api/v3/settings/providers  (%s record(s))" % (
        _num(len(records)) if isinstance(records, list) else "—"), width).rstrip())
    if isinstance(records, list) and records:
        for row in records[:max(2, height // 5)]:
            if isinstance(row, Mapping):
                lines.append(_FIT("  %-20s key %-8s protocol %-10s models %s" % (
                    str(row.get("id") or "—")[:20],
                    str(row.get("key_state") or "unset")[:8],
                    str(row.get("api_protocol") or "—")[:10],
                    _num(row.get("model_count"))), width).rstrip())
    elif isinstance(records, list):
        lines.append(_FIT("  No provider records. Press p for the writable provider overlay.",
                          width).rstrip())
    else:
        lines.append(_FIT("  — (%s)" % (_route_error(data, "providers") or "not read"),
                          width).rstrip())
    lines.append(_FIT("  p opens the writable provider overlay (a add k key f fetch s select "
                      "d delete b bind u unbind)", width).rstrip())
    lines.append("")
    lines.append(_FIT("HARNESS ROUTES  /api/v3/settings/harness-status", width).rstrip())
    if isinstance(routes, Mapping):
        for harness in sorted(routes)[:max(2, height // 5)]:
            row = routes[harness]
            if isinstance(row, Mapping):
                lines.append(_FIT("  %-12s %-18s %-8s %s" % (
                    harness[:12], str(row.get("provider_id") or "—")[:18],
                    str(row.get("key_state") or "—")[:8],
                    "READY" if row.get("schedulable") else "BLOCKED"), width).rstrip())
        if not routes:
            lines.append(_FIT("  No harness routes were read.", width).rstrip())
    else:
        lines.append(_FIT("  — (route not read)", width).rstrip())
    lines.append("")
    lines.append(_FIT("LOCAL ENGINES  /api/v3/settings/providers/local-engines", width).rstrip())
    engines = data.get("local_engines")
    if isinstance(engines, Mapping):
        selection = engines.get("selection") if isinstance(engines.get("selection"), Mapping) else {}
        active = selection.get("active") if isinstance(selection.get("active"), Mapping) else selection
        if active:
            window = active.get("context_window")
            lines.append(_FIT("  active %s · %s%s" % (
                active.get("engine") or "—", active.get("model") or "—",
                (" · %sK context" % round(float(window) / 1024.0))
                if isinstance(window, (int, float)) and window else " · context not published"),
                width).rstrip())
        else:
            lines.append(_FIT("  active — (not selected)", width).rstrip())
        rows = engines.get("engines") or engines.get("items") or []
        if isinstance(rows, list) and rows:
            for row in rows[:5]:
                if isinstance(row, Mapping):
                    available = row.get("available")
                    if available is None:
                        available = str(row.get("status") or row.get("state") or "") in (
                            "ready", "available", "listening")
                    detail = ("available · %s models" % _num(row.get("model_count"))
                              if available else
                              "unavailable — %s" % (row.get("reason") or "not running"))
                    lines.append(_FIT("  %-10s %s" % (
                        str(row.get("engine") or row.get("id") or row.get("name") or "—")[:10],
                        detail), width).rstrip())
                    models = row.get("models")
                    if available and isinstance(models, list) and models:
                        lines.append(_FIT("    %s" % ", ".join(str(m) for m in models[:3]),
                                          width).rstrip())
                    if row.get("base_url"):
                        lines.append(_FIT("    %s" % row.get("base_url"), width).rstrip())
        elif not rows:
            lines.append(_FIT("  — (no engines reported)", width).rstrip())
        lines.append(_FIT("  e  use local engine + model (confirmed; applies to next run)",
                          width).rstrip())
    else:
        lines.append(_FIT("  — (%s)" % (_route_error(data, "local_engines") or "not read"),
                          width).rstrip())
    lines.append("")
    lines.append(_FIT("CONTEXT FIELD  /api/v3/config", width).rstrip())
    lines.append(_FIT("  %s" % model.context_field_status(data), width).rstrip())
    if data.get("auth_error") or data.get("error"):
        lines.append(_FIT("STATE  %s" % str(data.get("auth_error") or data.get("error"))[:max(8, width - 7)],
                          width).rstrip())
    return [_FIT(line, width) for line in lines[:max(1, height)]]


# -------------------------------------------------- overlays and inspectors


HELP_ROWS: Tuple[Tuple[str, str], ...] = (
    ("prompt", "Type in the bottom prompt; Enter submit · Alt+Enter newline · / commands · : palette"),
    ("1-8", "Legacy shortcut: select surface 01-08"),
    ("c", "On Sources: open/close read-only sanitation"),
    ("p", "Toggle provider overlay (a k f s d b u; s/S select)"),
    ("r", "Refresh now (re-read sanitation/selected detail)"),
    ("q", "Quit the client (a service run keeps running)"),
    ("j/k, ↑/↓", "Move selection / scroll"),
    ("/", "Filter the current table; Esc clears"),
    ("Tab", "Accept next-step suggestion / cycle focus or tabs"),
    ("Enter", "Open selected item / plan / submit confirmed action"),
    ("Esc", "Close overlay/detail/cancel edit; base view exits"),
    ("S", "Stop selected active run after confirmation (Overview/Work/Runs only)"),
    ("f", "Toggle follow/stream in activity/log"),
    ("i", "Toggle details drawer"),
    ("Ctrl-C", "Quit client (q types in the prompt); Esc closes overlay/detail first"),
    ("?", "This help legend"),
    (": or Ctrl-K", "Command palette; /context /session /copy slash commands"),
    ("Ctrl-O", "Toggle transcript/detail overlay; scroll j/k PgUp/PgDn g/G; y copies OSC52"),
    ("Ctrl-A/E", "Composer beginning/end; Ctrl-W/U/K kill word/start/end; Ctrl-Y yank"),
    ("Ctrl-Z/Y", "Composer undo (Ctrl-Z) / redo (Alt-Z); Alt-B/F word move; Alt-D kill word"),
    ("Ctrl-J", "Composer newline (Alt/Shift-Enter); Ctrl-T expand/collapse pasted block"),
    ("Up/Down", "Composer history when composing; g/G jump to first/last row"),
    ("m", "Cycle permission mode read_only / confirm / auto_safe"),
    ("Approval", "1 yes · 2 session · 3 always (not destructive) · 4 no · 5 no+feedback; Tab preview"),
    ("F", "Toggle fullscreen focus layout (alternate screen in interactive mode)"),
    ("Work", "Typing composes; Tab accept suggestion; Enter plan then confirm"),
    ("Review", "a decision: explicit approve/reject/defer word + confirmation"),
    ("Cost", "b edit budget with confirmation"),
    ("Sources", "a text / l links / u upload file / d delete; confirmed"),
    ("Sources detail", "Enter source; Tab select pattern; t promote pattern*"),
    ("Runs", "Tab activity tabs; v advisory artifact review + acknowledge/dismiss*"),
    ("Settings", "e use local engine + model from discovery (confirmed)"),
)


def help_lines(width: int, height: int) -> List[str]:
    lines = [_FIT("HELP · SHORTCUTS", width).rstrip(), "-" * width]
    for key, meaning in HELP_ROWS[:max(1, height - 2)]:
        lines.append(_FIT("%-12s %s" % (key, meaning), width).rstrip())
    return [_FIT(line, width) for line in lines[:max(1, height)]]


def palette_lines(data: Mapping[str, Any], width: int, height: int,
                  state: Mapping[str, Any]) -> List[str]:
    query = str(state.get("palette_query") or "")
    matches = model.palette_rows(query)
    index = max(0, min(int(state.get("palette_index") or 0),
                       max(0, len(matches) - 1)))
    lines = [
        _FIT("COMMAND PALETTE  (existing actions only)", width).rstrip(),
        "-" * width,
        _FIT(": %s_" % query, width).rstrip(),
        "",
    ]
    if not matches:
        lines.append(_FIT("  No matching command.", width).rstrip())
    for pos, (label, _action) in enumerate(matches[:max(1, height - 6)]):
        marker = ">" if pos == index else " "
        lines.append(_FIT("%s %s" % (marker, label), width).rstrip())
    lines.append("")
    lines.append(_FIT("↑/↓ select · Enter run · Esc close · slash: /context /session /copy",
                      width).rstrip())
    return [_FIT(line, width) for line in lines[:max(1, height)]]


def approval_lines(prompt: Any, width: int, height: int) -> List[str]:
    """Ante-style numbered approval prompt with Tab preview and redacted data."""
    if isinstance(prompt, Mapping):
        action = str(prompt.get("action") or "action")
        preview = primitives.redact_preview(str(prompt.get("preview") or ""))
        destructive = bool(prompt.get("destructive"))
        choices = prompt.get("choices") or primitives.approval_labels(
            action, destructive=destructive)
        selected = int(prompt.get("selected") or 0)
        feedback_mode = bool(prompt.get("feedback_mode"))
        feedback = str(prompt.get("feedback") or "")
        preview_visible = bool(prompt.get("preview_visible"))
    else:
        action = str(getattr(prompt, "action", "action") or "action")
        preview = primitives.redact_preview(str(getattr(prompt, "preview", "") or ""))
        destructive = bool(getattr(prompt, "destructive", False))
        choices = getattr(prompt, "choices", None) or primitives.approval_labels(
            action, destructive=destructive)
        selected = int(getattr(prompt, "selected", 0) or 0)
        feedback_mode = bool(getattr(prompt, "feedback_mode", False))
        feedback = str(getattr(prompt, "feedback", "") or "")
        preview_visible = bool(getattr(prompt, "preview_visible", False))
    selected = max(0, min(selected, max(0, len(choices) - 1)))
    lines: List[str] = [
        _FIT("APPROVAL REQUIRED  ·  %s" % action, width).rstrip(),
        "-" * width,
    ]
    if destructive:
        lines.append(_FIT("DESTRUCTIVE: allow-always is disabled for this action.",
                          width).rstrip())
    for index, choice in enumerate(choices):
        marker = ">" if index == selected else " "
        label = primitives.redact_preview(str(choice.get("label") or ""))
        lines.append(_FIT("%s %s. %s" % (marker, choice.get("key") or index + 1, label),
                          width).rstrip())
    lines.append("")
    lines.append(_FIT("Preview [Tab toggles]: %s" % (
        "shown below (redacted)" if preview_visible else "hidden"), width).rstrip())
    body_room = max(1, height - len(lines) - 6)
    if preview_visible:
        for row in primitives.wrap_cells(preview or "(no preview)", max(8, width - 4))[:body_room]:
            lines.append(_FIT("  " + row, width).rstrip())
    lines.append("")
    if feedback_mode:
        lines.append(_FIT("Deny feedback (Enter submit, Esc back): %s" % feedback,
                          width).rstrip())
    lines.append(_FIT("1-5 choose · j/k or ↑/↓ move · Tab preview · Enter confirm · Esc deny",
                      width).rstrip())
    return [_FIT(line, width) for line in lines[:max(1, height)]]


def completion_lines(data: Mapping[str, Any], width: int, height: int,
                     state: Mapping[str, Any]) -> List[str]:
    """@ completion popup over workspace/source/run/mode candidates."""
    query = str(state.get("completion_query") or "")
    matches = model.composer_completions(data, query)
    index = max(0, min(int(state.get("completion_index") or 0),
                       max(0, len(matches) - 1)))
    lines = [
        _FIT("COMPLETE @  (workspace / source / run / mode)", width).rstrip(),
        "-" * width,
        _FIT("@%s_" % query, width).rstrip(),
        "",
    ]
    if not matches:
        lines.append(_FIT("  No completions for @%s" % query, width).rstrip())
    for pos, item in enumerate(matches[:max(1, height - 6)]):
        marker = ">" if pos == index else " "
        lines.append(_FIT("%s %s" % (marker, item), width).rstrip())
    lines.append("")
    lines.append(_FIT("↑/↓ select · Tab/Enter insert · Esc close · backspace edits query",
                      width).rstrip())
    return [_FIT(line, width) for line in lines[:max(1, height)]]


def context_lines(data: Mapping[str, Any], width: int, height: int,
                  state: Mapping[str, Any]) -> List[str]:
    """Read-only /context panel over config/context_field/status + compaction."""
    info = model.context_compaction(data, state)
    summary = info["summary"]
    lines: List[str] = [
        _FIT("CONTEXT · COMPACTION  (/context)", width).rstrip(),
        "-" * width,
        _FIT("context_field  %s" % info["field"], width).rstrip(),
        _FIT("field source   /api/v3/config", width).rstrip(),
        _FIT("usage source   %s" % info["source"], width).rstrip(),
    ]
    if summary.get("state") == "unknown":
        lines.append(_FIT("usage          unknown (no token usage reported; never 0)",
                          width).rstrip())
    else:
        lines.append(_FIT("usage          %s / %s tokens (%s%%) · state %s" % (
            summary.get("used"), summary.get("limit"), summary.get("percent"),
            summary.get("state")), width).rstrip())
        lines.append(_FIT("threshold      %s · remaining %s" % (
            summary.get("threshold"), summary.get("remaining")), width).rstrip())
    grid_width = min(40, max(8, width - 6))
    for row in primitives.context_grid(info["used"], info["limit"],
                                       width=grid_width, height=4):
        lines.append(_FIT("  " + row, width).rstrip())
    lines.append("")
    notice = primitives.compaction_notice(
        info["used"], info["limit"], trimmed_chars=info["trimmed_chars"],
        summary_written=True)
    lines.append(_FIT("compaction     %s" % notice, width).rstrip())
    lines.append(_FIT("trimmed        %d chars (head + newest tail kept)" %
                      int(info["trimmed_chars"]), width).rstrip())
    lines.append(_FIT("rings          events %d/%d · logs %d/%d" % (
        len(state.get("events") or []), model.EVENT_RING_LIMIT,
        len(state.get("log_lines") or []), model.LOG_RING_LIMIT),
        width).rstrip())
    lines.append("")
    lines.append(_FIT("session        %s · events %s · damaged %s" % (
        state.get("session_id") or "—", state.get("session_events", "—"),
        state.get("session_damaged", "—")), width).rstrip())
    lines.append(_FIT("permission     %s · attention %s" % (
        model.permission_mode(state),
        "on" if state.get("attention") else "off"), width).rstrip())
    lines.append("")
    lines.append(_FIT("Esc close · j/k PgUp/PgDn g/G scroll · /context slash command",
                      width).rstrip())
    scroll = max(0, int(state.get("overlay_scroll") or 0))
    if len(lines) > height:
        scroll = min(scroll, max(0, len(lines) - height))
        lines = lines[scroll:scroll + height]
    return [_FIT(line, width) for line in lines[:max(1, height)]]


def transcript_lines(data: Mapping[str, Any], width: int, height: int,
                     state: Mapping[str, Any]) -> List[str]:
    """Bounded transcript/detail overlay (Ctrl-O) with newest-tail retention."""
    text, removed = model.transcript_text(data, state)
    entries = text.splitlines() if text else []
    total = len(entries)
    notice = ""
    if removed:
        notice = "TRIM  trimmed %d chars; head + newest tail kept" % removed
    head_lines = [_FIT("TRANSCRIPT · DETAIL  (Ctrl-O to close)", width).rstrip(),
                  "-" * width]
    if notice:
        head_lines.append(_FIT(notice, width).rstrip())
    footer = _FIT("Esc/Ctrl-O close · j/k PgUp/PgDn g/G scroll · y copy OSC52 · q quit",
                  width).rstrip()
    body_room = max(1, height - len(head_lines) - 1)
    scroll = max(0, int(state.get("transcript_scroll") or 0))
    if not entries:
        body = ["No recorded events or log lines yet."]
        start = 0
        end = 0
    else:
        start = max(0, total - body_room - scroll)
        end = min(total, start + body_room)
        body = entries[start:end]
    header = _FIT("lines %d-%d of %d  ·  dropped events %s  ·  follow %s" % (
        (start + 1) if total else 0, end, total,
        state.get("dropped_events", 0),
        "on" if int(state.get("transcript_scroll") or 0) == 0 else "paused"),
        width).rstrip()
    lines = head_lines + [header] + body
    lines.append(footer)
    return [_FIT(line, width) for line in lines[:max(1, height)]]


_ROUTES = {
    0: ("/api/v3/observability", "/api/v3/health", "/api/v3/queue/depth",
        "/api/v3/agents", "/api/v3/runs", "/api/v3/cost/summary",
        "/api/v3/quality/summary", "/api/v3/config"),
    1: ("/api/v3/modes", "/api/v3/agent-plan", "/api/v3/workspace",
        "/api/v3/run", "/api/v3/stop/{task_id}"),
    2: ("/api/v3/sources", "/api/v3/sources/text", "/api/v3/sources/{source_id}",
        "/api/v3/system/sanitize (read-only)"),
    3: ("/api/v3/review/queue", "/api/v3/review/{item_id}",
        "/api/v3/review/{item_id}/decision", "/api/v3/review/bulk"),
    4: ("/api/v3/runs", "/api/v3/status/{task_id}", "/api/v3/runtime/status",
        "/api/v3/run-contract", "/api/v3/events/{task_id} (SSE)",
        "/api/v3/run/{task_id}/artefacts", "/api/v3/stop/{task_id}"),
    5: ("/api/v3/quality/summary", "/api/v3/quality/checks",
        "/api/v3/quality/invariants", "/api/v3/quality/trend",
        "/api/v3/quality/blind-spots", "/api/v3/quality/calibration",
        "/api/v3/quality/ablation"),
    6: ("/api/v3/cost/summary", "/api/v3/cost/pareto", "/api/v3/cost/budget",
        "POST /api/v3/cost/budget"),
    7: ("/api/v3/settings/providers", "/api/v3/settings/harness-status",
        "/api/v3/settings/mappings", "/api/v3/settings/providers/local-engines",
        "/api/v3/config"),
}
_BOUNDARIES = {
    0: ("Read-only projection: writes nothing.",),
    1: ("Writes POST /api/v3/run after", "plan + confirmation; stop uses", "POST /api/v3/stop/{task_id} with confirm."),
    2: ("a/d write sources only after", "confirmation; sanitation view is", "read-only and never applies."),
    3: ("Decisions write /review/{id}/decision", "only after an explicit decision", "word and confirmation."),
    4: ("Stop writes /stop/{task_id} only", "after confirmation; the TUI", "never sends a local signal."),
    5: ("Read-only quality drill-down.", "No writes; missing data is —."),
    6: ("b writes /cost/budget only", "after confirmation; no value", "is invented when unmeasured."),
    7: ("Provider overlay writes", "/settings/providers and", "/settings/mappings. This pane reads."),
}


def inspector_lines(data: Mapping[str, Any], width: int, selected: int,
                    state: Mapping[str, Any]) -> List[str]:
    surface = SURFACES[max(0, min(selected, len(SURFACES) - 1))][1]
    lines = [
        "INSPECTOR".ljust(width), "-" * width,
        "SCOPE",
        _FIT("surface   %s" % surface.lower(), width).rstrip(),
        _FIT("sub       %s" % (state.get("detail") or DEFAULT_SUBS[selected]),
            width).rstrip(),
    ]
    if selected == 4:
        row = model.selected_run(data, state)
        lines.append(_FIT("selected  %s" % ((row or {}).get("task_id") or "—"),
                          width).rstrip())
    elif selected == 5:
        lines.append(_FIT("tab       %s" % (state.get("quality_tab") or "summary"),
                          width).rstrip())
    elif selected == 1:
        lines.append(_FIT("mode      %s" % (
            state.get("composer_mode") or data.get("mode") or "—"), width).rstrip())
    lines.extend([
        "",
        "PROVENANCE",
    ])
    current = str(state.get("quality_tab") or "")
    for route in _ROUTES.get(selected, ())[:7]:
        if selected == 5 and current and current != "summary" and \
                not route.endswith("/" + current) and not route.endswith("/quality/" + current):
            continue
        lines.append(_FIT("  %s" % route, width).rstrip())
    lines.append("")
    lines.append("BOUNDARY")
    for line in _BOUNDARIES.get(selected, ("Reads through the local API.",)):
        lines.append(_FIT(line, width).rstrip())
    lines.extend([
        "",
        "HEALTH",
        _FIT("connection  %s" % (
            "auth_required" if data.get("auth_error")
            else "offline" if data.get("error") else "live"), width).rstrip(),
        _FIT("auth source %s" % (data.get("auth_source") or "—"), width).rstrip(),
        _FIT("context     %s" % model.context_field_status(data), width).rstrip(),
        "",
        "LATEST",
        _FIT("updated     %s" % _stamp(data.get("at")), width).rstrip(),
        _FIT("version     9.10", width).rstrip(),
        _FIT("route       #/%s/%s" % (
            surface.lower(), DEFAULT_SUBS[selected]), width).rstrip(),
        "",
        "CELL SOURCES",
        _FIT("run  /api/v3/runs", width).rstrip(),
        _FIT("stage /api/v3/status/{task_id}", width).rstrip(),
        _FIT("agents /api/v3/runtime/status", width).rstrip(),
        _FIT("spend /api/v3/cost/summary", width).rstrip(),
        _FIT("checks /api/v3/quality/summary", width).rstrip(),
        _FIT("queue /api/v3/queue/depth", width).rstrip(),
        _FIT("context /api/v3/config", width).rstrip(),
        _FIT("conn /api/v3/health", width).rstrip(),
    ])
    return [_FIT(line, width) for line in lines]


def quality_inspector(data: Mapping[str, Any], width: int,
                      state: Mapping[str, Any]) -> List[str]:
    tab = str(state.get("quality_tab") or "summary")
    lines = [
        "INSPECTOR".ljust(width), "-" * width,
        "SCOPE",
        _FIT("surface   quality", width).rstrip(),
        _FIT("drill     %s" % tab, width).rstrip(),
        "",
        "PROVENANCE",
        _FIT("  /api/v3/quality/summary", width).rstrip(),
        _FIT("  /api/v3/quality/%s" % tab, width).rstrip(),
        "",
        "DETAIL /api/v3/quality/%s" % tab,
    ]
    lines.extend(_quality_detail(data, tab, width, 12)[:12])
    lines.extend([
        "",
        "BOUNDARY",
        _FIT("Read-only route summary;", width).rstrip(),
        _FIT("no writes, no invented values.", width).rstrip(),
        "",
        "HEALTH",
        _FIT("connection  %s" % (
            "auth_required" if data.get("auth_error")
            else "offline" if data.get("error") else "live"), width).rstrip(),
        _FIT("auth source %s" % (data.get("auth_source") or "—"), width).rstrip(),
        "",
        "LATEST",
        _FIT("updated     %s" % _stamp(data.get("at")), width).rstrip(),
        _FIT("version     9.10", width).rstrip(),
        _FIT("route       #/quality/%s" % tab, width).rstrip(),
    ])
    return [_FIT(line, width) for line in lines]


def footer_for(view: int, selected: int, state: Mapping[str, Any]) -> str:
    confirm = str(state.get("confirm") or "")
    if confirm == "stop":
        return "STOP RUN %s? [y/N]  ·  POST /api/v3/stop/{task_id}  ·  Esc cancels" % (
            state.get("confirm_task_id") or "—")
    if confirm == "budget":
        return "SET BUDGET %s? [y/N]  ·  Esc cancels" % (state.get("confirm_budget_usd") or "—")
    if confirm == "source_delete":
        return "DELETE SOURCE %s? [y/N]  ·  Esc cancels" % (state.get("confirm_source_id") or "—")
    if view == 1:
        return ("a add   k key   f fetch   s select   d delete   b bind   u unbind   "
                "↑↓ select   p close   q quit")
    if view == 2:
        return "c close   r rescan   q quit   ·   read-only: no apply, no delete"
    if state.get("overlay") == "help":
        return "? or Esc close help   ·   read-only legend"
    if state.get("overlay") == "palette":
        return "type to filter   ↑↓ select   Enter run   Esc close   slash commands: /context /session"
    if state.get("overlay") == "completion":
        return "type to filter @ · ↑/↓ select · Tab/Enter insert · Esc close"
    if state.get("overlay") == "approval":
        return "1 yes · 2 session · 3 always (not destructive) · 4 no · 5 no+feedback · Tab preview · Esc deny"
    if state.get("overlay") == "context":
        return "Esc close   j/k PgUp/PgDn g/G scroll   read-only context/compaction panel"
    if state.get("overlay") == "transcript":
        return "Esc/Ctrl-O close   j/k PgUp/PgDn g/G scroll   y copy OSC52   r refresh   q quit"
    if int(selected) == 1 and state.get("composer_open"):
        return ("type task   Tab field   Enter plan/confirm   Esc cancel   "
                "Ctrl-A/E/W/K/U/Y/Z   Ctrl-T paste   Ctrl-K/ slash")
    if int(selected) == 4:
        return "1-8  j/k  / filter  Enter detail  Tab tab  f follow  v advisory*  S stop*  ? help  q quit"
    if int(selected) == 3:
        return "1-8  j/k  a decide*  Enter detail  v advisory*  / filter  S stop*  ? help  q quit"
    if int(selected) == 2:
        return "1-8  c sanitation  a text*  l link*  u file*  d delete*  Enter detail  ? help  q quit"
    if int(selected) == 6:
        return "1-8  b budget*  r refresh  / filter  c sanitation  p providers  ? help  q quit"
    if int(selected) == 7:
        return "1-8  p providers  e local engine*  c sanitation  / filter  ? help  r refresh  q quit"
    return ("1-8 surface  j/k row  / filter  c san  p prov  S stop*  f follow  "
            "m perm  F full  Ctrl-O transcript  ? help  r  q quit")
