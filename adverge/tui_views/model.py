"""Pure state, reducers, auth resolution and key dispatch for the coding TUI.

Nothing here imports curses or opens a network connection. The interactive
client in :mod:`adverge.tui` calls these functions, and the deterministic tests
exercise them with plain dictionaries so state transitions stay reproducible.
"""
from __future__ import annotations

import json
import os
import re
import stat
import unicodedata
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from . import primitives

EVENT_RING_LIMIT = 10000
LOG_RING_LIMIT = 2000
TASK_DESCRIPTION_LIMIT = 20000
MIN_WIDTH = 80
MIN_HEIGHT = 24
SURFACE_IDS = ("overview", "work", "sources", "review", "runs",
               "quality", "cost", "settings")
ACTIVITY_TABS = ("trace", "agents", "log", "artefacts")

#: Context/compaction + transcript limits (bounded, newest tail preserved).
CONTEXT_TRIM_CHARS = 20000
MESSAGE_TRIM_CHARS = 4000
TRANSCRIPT_MAX_CHARS = 40000

#: Status aliases the service's run contract also accepts; duplicated here so
#: the pure renderer never imports the engine and a fixture works offline.
STATUS_ALIASES = {
    "submitted": "queued",
    "pending": "queued",
    "in_progress": "running",
    "started": "running",
    "stopping": "cancelling",
    "ok": "completed",
    "success": "completed",
    "winner_selected": "completed",
    "no_improvement": "completed",
    "no_lift": "completed",
    "error": "failed",
    "halted": "interrupted",
    "stopped": "cancelled",
    "absent": "unknown",
    # Generic terminal result.json words across AC modes (task tree included):
    # a parked run needs a human decision; an exhausted run is partial work.
    "parked": "blocked",
    "exhausted": "partial",
}
_STATUS_STATES = {
    "queued": {"terminal": False, "active": True, "cancellable": True},
    "starting": {"terminal": False, "active": True, "cancellable": True},
    "running": {"terminal": False, "active": True, "cancellable": True},
    "cancelling": {"terminal": False, "active": True, "cancellable": False},
    "completed": {"terminal": True, "active": False, "cancellable": False},
    "partial": {"terminal": True, "active": False, "cancellable": False},
    "failed": {"terminal": True, "active": False, "cancellable": False},
    "blocked": {"terminal": True, "active": False, "cancellable": False},
    "timeout": {"terminal": True, "active": False, "cancellable": False},
    "interrupted": {"terminal": True, "active": False, "cancellable": False},
    "cancelled": {"terminal": True, "active": False, "cancellable": False},
    "unknown": {"terminal": False, "active": False, "cancellable": False},
}

# ------------------------------------------------------- approval/permissions


def permission_mode(state: Optional[Mapping[str, Any]] = None) -> str:
    mode = str((state or {}).get("permission_mode") or "confirm")
    return mode if mode in primitives.PERMISSION_MODES else "confirm"


def permission_manager(state: Optional[Mapping[str, Any]] = None,
                       save_always: Optional[Any] = None
                       ) -> primitives.PermissionManager:
    grants = (state or {}).get("permission_grants") or ()
    always = (state or {}).get("permission_always_grants") or ()
    return primitives.PermissionManager(
        permission_mode(state),
        session_grants=[str(item) for item in grants],
        always_grants=[str(item) for item in always],
        save_always=save_always)


def cycle_permission_mode(state: Dict[str, Any]) -> str:
    manager = permission_manager(state)
    state["permission_mode"] = manager.cycle_mode()
    return state["permission_mode"]


def approval_snapshot(action: str, preview: str = "", *,
                      destructive: bool = False) -> Dict[str, Any]:
    """A serialisable redacted approval prompt for state/overlay rendering."""
    prompt = primitives.ApprovalPrompt(action=str(action or "action"),
                                       preview=preview,
                                       destructive=bool(destructive))
    return {"action": prompt.action, "preview": prompt.preview,
            "destructive": prompt.destructive, "selected": 0,
            "feedback_mode": False, "feedback": "",
            "preview_visible": False,
            "choices": [dict(choice) for choice in prompt.choices]}


def approval_prompt_from_state(state: Mapping[str, Any]) -> primitives.ApprovalPrompt:
    payload = state.get("approval") if isinstance(state.get("approval"), Mapping) else {}
    prompt = primitives.ApprovalPrompt(
        action=str(payload.get("action") or "action"),
        preview=str(payload.get("preview") or ""),
        destructive=bool(payload.get("destructive")))
    try:
        prompt.selected = max(0, min(len(prompt.choices) - 1,
                                     int(payload.get("selected") or 0)))
    except (TypeError, ValueError):
        prompt.selected = 0
    prompt.feedback_mode = bool(payload.get("feedback_mode"))
    prompt.feedback = str(payload.get("feedback") or "")
    prompt.preview_visible = bool(payload.get("preview_visible"))
    return prompt


# ------------------------------------------------------------ composer editor


def composer_editor(state: Dict[str, Any]) -> primitives.LineEditor:
    """Return the state's LineEditor, syncing external ``composer_text`` edits."""
    editor = state.get("_editor")
    current = str(state.get("composer_text") or "")
    if not isinstance(editor, primitives.LineEditor):
        editor = primitives.LineEditor(current, history=[
            str(item) for item in (state.get("composer_history") or [])])
        cursor = state.get("composer_cursor")
        if isinstance(cursor, int) and 0 <= cursor <= len(current):
            editor.cursor = cursor
        state["_editor"] = editor
        return editor
    if editor.text != current:
        # Direct state edits (tests/restore) reset the cursor to the end.
        editor.text = current
        editor.cursor = len(current)
    history = [str(item) for item in (state.get("composer_history") or [])]
    if list(editor.history) != history:
        editor.history = list(history)
        editor.history_pos = len(editor.history)
    return editor


def _sync_composer(state: Dict[str, Any], editor: primitives.LineEditor) -> None:
    state["composer_text"] = editor.text
    state["composer_cursor"] = editor.cursor
    state["composer_history"] = list(editor.history)


def composer_paste(state: Dict[str, Any], text: str) -> Dict[str, Any]:
    """Paste helper usable by tests/loop; large pastes collapse to a token."""
    editor = composer_editor(state)
    token = editor.insert_paste(str(text or ""))
    _sync_composer(state, editor)
    state["composer_confirm"] = False
    return state


def composer_visible_text(state: Mapping[str, Any]) -> str:
    """What the composer pane shows; paste tokens expand on Ctrl-T."""
    editor = state.get("_editor")
    raw = str(state.get("composer_text") or "")
    if isinstance(editor, primitives.LineEditor):
        if state.get("composer_tokens_expanded"):
            return editor.expanded_text()
        return editor.text
    return raw


def composer_completions(data: Mapping[str, Any], query: str = "") -> List[str]:
    """@-completion candidates from already-loaded workspace/source/run/mode data."""
    needle = str(query or "").strip().lower().lstrip("@")
    candidates: List[str] = []
    workspace = data.get("workspace")
    if isinstance(workspace, Mapping):
        for key in ("active_path", "design_workspace", "curated_root"):
            value = workspace.get(key)
            if isinstance(value, str) and value.strip():
                candidates.append("@workspace:%s" % value.strip())
    sources = data.get("sources")
    source_rows = sources.get("items") if isinstance(sources, Mapping) else None
    if isinstance(source_rows, list):
        for row in source_rows[:50]:
            if isinstance(row, Mapping) and row.get("id"):
                candidates.append("@source:%s" % row["id"])
    rows = run_rows(data)
    for row in rows[:50]:
        task_id = row.get("task_id") or row.get("id")
        if task_id:
            candidates.append("@run:%s" % task_id)
    modes_payload = data.get("modes")
    modes = modes_payload.get("modes") if isinstance(modes_payload, Mapping) else None
    if isinstance(modes, Mapping):
        for name in modes:
            candidates.append("@mode:%s" % name)
    elif isinstance(modes, list):
        for row in modes:
            name = row.get("id") if isinstance(row, Mapping) else row
            if name:
                candidates.append("@mode:%s" % name)
    seen: List[str] = []
    for item in candidates:
        if item not in seen and (not needle or needle in item.lower()):
            seen.append(item)
    return seen[:50]


# ------------------------------------------------------- context / compaction


def _as_int(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return None
    return number if number >= 0 else None


def context_usage(data: Mapping[str, Any]) -> Dict[str, Any]:
    """Read reported token usage; unknown stays None, never a fabricated zero."""
    used: Optional[int] = None
    limit: Optional[int] = None
    source = "unknown"
    containers = []
    for key in ("context", "context_usage", "run_status", "status"):
        payload = data.get(key)
        if isinstance(payload, Mapping):
            containers.append((key, payload))
    for name, payload in containers:
        nested = payload.get("context") if isinstance(payload.get("context"), Mapping) else None
        for candidate in ((payload, nested) if nested else (payload,)):
            if not isinstance(candidate, Mapping):
                continue
            for key in ("used", "total_input_tokens", "context_used",
                        "tokens_used", "used_tokens"):
                value = _as_int(candidate.get(key))
                if value is not None:
                    used = value
                    source = "/".join(part for part in ("api", name, key) if part)
                    break
            for key in ("limit", "context_window_size", "context_limit",
                        "context_window", "max_tokens", "limit_tokens"):
                value = _as_int(candidate.get(key))
                if value is not None:
                    limit = value
                    if source == "unknown":
                        source = "/".join(part for part in ("api", name, key) if part)
                    break
            if used is not None and limit is not None:
                break
        if used is not None and limit is not None:
            break
    if limit is None:
        engines = data.get("local_engines")
        selection = engines.get("selection") if isinstance(engines, Mapping) else None
        active = selection.get("active") if isinstance(selection, Mapping) else None
        if isinstance(active, Mapping):
            limit = _as_int(active.get("context_window"))
            if limit is not None and source == "unknown":
                source = "api/local_engines/selection/active/context_window"
    return {"used": used, "limit": limit, "source": source}


def context_compaction(data: Mapping[str, Any],
                       state: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    usage = context_usage(data)
    summary = primitives.context_summary(usage["used"], usage["limit"])
    trimmed = _as_int((state or {}).get("trimmed_chars")) or 0
    notice = ""
    if trimmed and summary["state"] == "unknown":
        suffix = ("summary written" if bool((state or {}).get("summary_written", True))
                  else "summary unavailable; newest material kept")
        notice = ("compaction %s · context: unknown · trimmed %d chars (head + newest tail kept)"
                  % (suffix, trimmed))
    elif trimmed or summary["state"] in ("compact", "overflow"):
        notice = primitives.compaction_notice(
            usage["used"], usage["limit"], trimmed_chars=trimmed,
            summary_written=bool((state or {}).get("summary_written", True)))
    return {"used": usage["used"], "limit": usage["limit"],
            "source": usage["source"], "summary": summary,
            "trimmed_chars": trimmed, "notice": notice,
            "field": context_field_status(data)}


def trim_message(text: str, max_chars: int = MESSAGE_TRIM_CHARS) -> Tuple[str, int]:
    """Trim one oversized log/message keeping head and newest tail."""
    trimmed, did_trim, removed = primitives.trim_preserving_edges(
        str(text or ""), max_chars, head_ratio=0.3)
    return (trimmed if did_trim else str(text or "")), removed


def transcript_entries(data: Mapping[str, Any], state: Mapping[str, Any]) -> List[str]:
    """Render bounded transcript lines from recorded events/log lines + run facts."""
    lines: List[str] = []
    events = state.get("events")
    if isinstance(events, list):
        for event in events:
            if not isinstance(event, Mapping):
                continue
            message = str(event.get("message") or event.get("detail")
                          or event.get("type") or "").strip()
            if not message:
                continue
            header = " ".join(part for part in (
                str(event.get("seq")) if event.get("seq") is not None else "",
                str(event.get("kind") or event.get("type") or "event"),
                str(event.get("phase") or ""),
                str(event.get("severity") or "")) if part)
            lines.append(("event %s: %s" % (header, message)).strip())
    row = selected_run(data, state) or active_run(data)
    if isinstance(row, Mapping):
        lines.append("run %s: status=%s" % (
            row.get("task_id") or row.get("id") or "—",
            status_word(row.get("status"), data.get("contract"))))
    stream = str(state.get("stream_state") or "")
    if stream and stream != "idle":
        lines.append("stream: %s %s" % (stream, state.get("stream_message") or ""))
    logs = state.get("log_lines")
    if isinstance(logs, list):
        for raw in logs:
            text = str(raw or "").strip()
            if text:
                lines.append("log: %s" % text)
    return lines


def transcript_text(data: Mapping[str, Any], state: Mapping[str, Any],
                    max_chars: int = TRANSCRIPT_MAX_CHARS) -> Tuple[str, int]:
    """Joined transcript trimmed head+tail, returning (text, removed_chars)."""
    entries = transcript_entries(data, state)
    kept_entries: List[str] = []
    removed_entries = 0
    for entry in entries:
        if len(entry) > MESSAGE_TRIM_CHARS:
            entry_trimmed, did, removed = primitives.trim_preserving_edges(
                entry, MESSAGE_TRIM_CHARS, head_ratio=0.25)
            if did:
                entry = entry_trimmed
                removed_entries += removed
        kept_entries.append(entry)
    joined = "\n".join(kept_entries)
    trimmed, did, removed = primitives.trim_preserving_edges(
        joined, max_chars, head_ratio=0.25,
        marker="\n... [transcript trimmed %d chars; head+newest tail kept] ...\n")
    total_removed = removed_entries + removed
    if not total_removed:
        return joined, 0
    return (trimmed if did else joined), total_removed


def adaptive_poll_interval(interval: float, *, active: bool = False,
                           error_count: int = 0) -> float:
    """Poll interval using the shared adaptive backoff (active=2s, idle=interval)."""
    idle = max(1.0, float(interval))
    active_floor = min(2.0, idle) if active else idle
    return primitives.adaptive_interval(
        active, active_s=active_floor, idle_s=idle,
        error_count=error_count, max_s=max(60.0, idle))


# ---------------------------------------------------------------- cell width


def cell_width(text: Any) -> int:
    """Terminal cell width of *text* (wide/CJK = 2, combining = 0)."""
    value = "" if text is None else str(text)
    width = 0
    for char in value:
        if unicodedata.combining(char):
            continue
        category = unicodedata.category(char)
        if category in ("Mn", "Me", "Cf"):
            continue
        width += 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
    return width


def truncate_cells(value: Any, width: int) -> str:
    """Keep the longest prefix of *value* that fits *width* terminal cells."""
    text = "" if value is None else str(value)
    if width <= 0:
        return ""
    out: List[str] = []
    used = 0
    for char in text:
        char_width = cell_width(char)
        if used + char_width > width:
            break
        out.append(char)
        used += char_width
    return "".join(out)


def pad_cells(value: Any, width: int) -> str:
    """Pad *value* with spaces to the exact terminal-cell *width*."""
    clipped = truncate_cells(value, width)
    return clipped + " " * max(0, width - cell_width(clipped))


def clip_text(value: Any, width: int) -> str:
    """Existing clip grammar: trailing ``~`` when text is wider than *width*."""
    text = "" if value is None else str(value)
    if width <= 0:
        return ""
    if cell_width(text) <= width:
        return pad_cells(text, width)
    if width <= 1:
        return truncate_cells(text, width).ljust(width)
    return pad_cells(truncate_cells(text, width - 1) + "~", width)


def fit_text(value: Any, width: int) -> str:
    """Existing fit grammar: hard truncate then pad to *width* cells."""
    return pad_cells("" if value is None else str(value), width)


# --------------------------------------------------------------- auth source


def _key_file(env: Mapping[str, str]) -> Path:
    override = str(env.get("ADVERGE_STATE_DIR") or "").strip()
    if override:
        return Path(override).expanduser() / "api_key"
    try:
        from adverge.security import secrets_store
        return Path(secrets_store.state_dir()) / "api_key"
    except Exception:  # pragma: no cover - fallback only on a broken import
        return Path.home() / ".config" / "peerforge" / "state" / "api_key"


def resolve_auth(env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
    """Resolve the headless bearer key without ever returning it in a log line.

    Order is exact: ``ADVERGE_API_KEY`` first, then the documented 0600 key
    file at ``<ADVERGE_STATE_DIR>/api_key`` (or
    ``secrets_store.state_dir()/api_key``). A key file whose mode grants group
    or world access is ignored and named as insecure.
    """
    source = dict(os.environ if env is None else env)
    key = str(source.get("ADVERGE_API_KEY") or "").strip()
    path = _key_file(source)
    path_text = str(path)
    if key:
        return {"key": key, "source": "env:ADVERGE_API_KEY", "path": path_text,
                "state": "present", "file_state": "unused"}
    file_state = "missing"
    try:
        info = path.lstat()
    except OSError:
        info = None
    if info is not None:
        if not stat.S_ISREG(info.st_mode):
            file_state = "not_regular"
        elif stat.S_IMODE(info.st_mode) & 0o077:
            file_state = "insecure_permissions"
        else:
            try:
                text = path.read_text(encoding="utf-8")
                candidate = text.strip().splitlines()[0].strip() if text.strip() else ""
            except (OSError, UnicodeError):
                candidate = ""
                file_state = "unreadable"
            if candidate:
                return {"key": candidate, "source": "keyfile:%s" % path_text,
                        "path": path_text, "state": "present",
                        "file_state": "present"}
            if file_state == "missing":
                file_state = "empty" if info is not None else "missing"
    return {"key": "", "source": "none", "path": path_text,
            "state": "unset", "file_state": file_state}


def auth_hint(auth: Mapping[str, Any]) -> str:
    """Name where the bearer key came from (or where it was looked for)."""
    source = str(auth.get("source") or "none")
    if source == "env:ADVERGE_API_KEY":
        return "ADVERGE_API_KEY (environment)"
    if source.startswith("keyfile:"):
        return "key file %s" % (auth.get("path") or source[len("keyfile:"):])
    path = auth.get("path") or "state_dir/api_key"
    detail = auth.get("file_state") or "missing"
    if detail == "insecure_permissions":
        return "ADVERGE_API_KEY unset; key file %s is not 0600 (ignored)" % path
    return "ADVERGE_API_KEY unset; key file %s %s" % (path, detail)


# --------------------------------------------------------------- API errors


_ERROR_RE = re.compile(
    r"^ERROR:\s*(?P<method>[A-Z]+)\s+(?P<path>\S+)\s+->\s+HTTP\s+"
    r"(?P<code>\d+):\s*(?P<body>.*)$", re.S)
_RETRY_RE = re.compile(r"Retry-After:\s*([^\]\s]+)", re.I)


def _detail_from_body(body: str) -> str:
    text = (body or "").strip()
    if not text:
        return ""
    try:
        payload = json.loads(text)
    except ValueError:
        return text[:300]
    if isinstance(payload, dict):
        detail = payload.get("detail")
        if isinstance(detail, str):
            return detail[:300]
        if isinstance(detail, dict):
            word = detail.get("error") or detail.get("code") or ""
            rest = detail.get("detail") or detail.get("message") or ""
            return ("%s: %s" % (word, rest) if word and rest else
                    str(word or rest))[:300]
        for key in ("error", "reason", "message"):
            if payload.get(key):
                return str(payload[key])[:300]
        return text[:300]
    return text[:300]


def classify_error(exc: Any) -> Dict[str, Any]:
    """Map a SystemExit/HTTP error into a named refusal the panes can render."""
    text = str(exc)
    match = _ERROR_RE.search(text)
    if match:
        code = int(match.group("code"))
        body = match.group("body")
        detail = _detail_from_body(body)
        lowered = (body + " " + detail).lower()
        if code == 401:
            kind = "auth_required"
        elif code == 403:
            kind = "forbidden"
        elif code == 404:
            kind = "not_found"
        elif code == 409:
            kind = "conflict"
        elif code == 422:
            kind = "invalid_request"
        elif code == 429:
            kind = "queue_full" if "queue" in lowered else "rate_limited"
        elif code >= 500:
            kind = "server_error"
        else:
            kind = "http_error"
        retry = _RETRY_RE.search(text)
        retry_after = retry.group(1) if retry else None
        if retry_after is None:
            try:
                payload = json.loads(body)
                if isinstance(payload, dict) and payload.get("retry_after"):
                    retry_after = str(payload["retry_after"])
            except ValueError:
                pass
        return {"kind": kind, "status": code, "detail": detail,
                "method": match.group("method"), "path": match.group("path"),
                "retry_after": retry_after, "raw": text}
    lowered = text.lower()
    if "not running" in lowered or "connection refused" in lowered:
        kind = "service_unavailable"
    else:
        kind = "error"
    detail = re.sub(r"^ERROR:\s*", "", text).strip()
    return {"kind": kind, "status": None, "detail": detail[:300],
            "method": "", "path": "", "retry_after": None, "raw": text}


def error_message(exc: Any, auth: Optional[Mapping[str, Any]] = None) -> str:
    """One honest status sentence for a classified refusal."""
    info = classify_error(exc)
    kind = info["kind"]
    if kind == "auth_required":
        hint = auth_hint(auth or {})
        return ("auth_required: %s %s -> HTTP 401 (key source: %s; writes disabled; "
                "fix the key and press r)" % (
                    info.get("method") or "GET", info.get("path") or "?",
                    hint))
    if kind == "queue_full":
        retry = (" Retry-After %ss." % info["retry_after"]) if info.get("retry_after") else ""
        return "queue_full: HTTP 429 %s.%s" % (info.get("detail") or "queue is full", retry)
    if kind == "rate_limited":
        retry = (" Retry-After %ss." % info["retry_after"]) if info.get("retry_after") else ""
        return "rate_limited: HTTP 429 %s.%s" % (info.get("detail") or "slow down", retry)
    if kind == "forbidden":
        return "forbidden: HTTP 403 %s" % (info.get("detail") or "origin/host refused")
    if kind == "not_found":
        return "not_found: HTTP 404 %s" % (info.get("detail") or "missing")
    if kind == "conflict":
        return "conflict: HTTP 409 %s" % (info.get("detail") or "already terminal")
    if kind == "invalid_request":
        return "invalid_request: HTTP 422 %s" % (info.get("detail") or "refused")
    if kind == "service_unavailable":
        return "service unavailable: %s" % (info.get("detail") or "service not running")
    if kind == "server_error":
        return "server_error: HTTP %s %s" % (info.get("status"), info.get("detail"))
    return "%s: %s" % (kind, info.get("detail") or str(exc)[:200])


# -------------------------------------------------------------- run lifecycle


def canonical_status(status: Any, contract: Optional[Mapping[str, Any]] = None) -> str:
    """Canonical state word; unknown words stay ``unknown`` (never ok/failed)."""
    text = str(status or "").strip().lower()
    states = dict(_STATUS_STATES)
    aliases = dict(STATUS_ALIASES)
    if isinstance(contract, Mapping):
        for name, row in (contract.get("states") or {}).items():
            if isinstance(row, Mapping):
                states[str(name)] = {
                    "terminal": bool(row.get("terminal")),
                    "active": bool(row.get("active")),
                    "cancellable": bool(row.get("cancellable")),
                }
        for key, value in (contract.get("aliases") or {}).items():
            aliases[str(key)] = str(value)
    if text in states:
        return text
    return aliases.get(text, "unknown")


def status_facts(status: Any, contract: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    state = canonical_status(status, contract)
    row = dict(_STATUS_STATES.get(state) or _STATUS_STATES["unknown"])
    row["state"] = state
    row["observed"] = str(status or "")
    return row


def status_word(status: Any, contract: Optional[Mapping[str, Any]] = None) -> str:
    """Render an unknown status as ``unknown`` with no silent success mapping."""
    return canonical_status(status, contract) or "unknown"


def mode_plan_row(data: Mapping[str, Any], mode: Any) -> Optional[Dict[str, Any]]:
    """The mode's recorded phase flags for the generic rounds/phase line."""
    wanted = str(mode or "")
    if not wanted:
        return None
    payload = data.get("modes")
    rows = payload.get("modes") if isinstance(payload, Mapping) else None
    row: Optional[Mapping[str, Any]] = None
    if isinstance(rows, Mapping):
        candidate = rows.get(wanted)
        if isinstance(candidate, Mapping):
            row = candidate
    elif isinstance(rows, list):
        for candidate in rows:
            if isinstance(candidate, Mapping) and str(candidate.get("id") or "") == wanted:
                row = candidate
                break
    if row is None:
        return None
    flags = {key: row.get(key) for key in ("critique", "revise", "verify")}
    if not all(isinstance(value, bool) for value in flags.values()):
        return None
    return {
        "critique": flags["critique"],
        "revise": flags["revise"],
        "verify": flags["verify"],
        "roles": list(row.get("roles") or []) if isinstance(row.get("roles"), list) else [],
        "select": str(row.get("select") or ""),
    }


def mode_phase_text(data: Mapping[str, Any], mode: Any) -> str:
    """Mode-aware phase order (GENERATE -> ...) from the mode plan flags."""
    if not str(mode or ""):
        return ""
    row = mode_plan_row(data, mode)
    if row is None:
        return "MODE PHASES  GENERATE → CRITIQUE → REVISE → VERIFY (mode plan not reported)"
    phases = ["GENERATE"]
    if row["critique"]:
        phases.append("CRITIQUE")
    if row["revise"]:
        phases.append("REVISE")
    if row["verify"]:
        phases.append("VERIFY")
    return "MODE PHASES  " + " → ".join(phases)


def task_tree_view(data: Mapping[str, Any], state: Optional[Mapping[str, Any]] = None,
                   selected: Optional[Mapping[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """Task-tree lane/status for the selected run, from the status/result payload."""
    row = selected if isinstance(selected, Mapping) else (selected_run(data, state) or {})
    selected_id = str((state or {}).get("selected_run_id")
                      or row.get("task_id") or row.get("id") or "")
    status_payload = data.get("run_status")
    status = {}
    if isinstance(status_payload, Mapping):
        sid = str(status_payload.get("task_id") or "")
        if not sid or not selected_id or sid == selected_id:
            status = dict(status_payload)
    result_payload = data.get("result")
    result = {}
    if isinstance(result_payload, Mapping):
        rid = str(result_payload.get("task_id") or "")
        if not rid or not selected_id or rid == selected_id:
            result = dict(result_payload)
    merged: Dict[str, Any] = {}
    for source in (row, result, status):
        for key, value in source.items():
            if value is not None and (key not in merged or merged[key] in (None, "", [])):
                merged[key] = value
    mode = str(merged.get("mode") or row.get("mode") or "")
    tree = merged.get("task_tree") if isinstance(merged.get("task_tree"), Mapping) else {}
    coordination = merged.get("coordination") if isinstance(merged.get("coordination"), Mapping) else {}
    if not tree and coordination:
        board = coordination.get("board") if isinstance(coordination.get("board"), Mapping) else {}
        tree = {
            "root": coordination.get("root"),
            "lead": coordination.get("lead"),
            "progress": dict(coordination.get("progress") or {}),
            "summary": dict(board),
            "source": "coordination",
        }
    if not tree and mode != "swarm_tasktree":
        return None
    if tree:
        tree = dict(tree)
        tree.setdefault("lead", merged.get("lead"))
        helpers = merged.get("helpers") if isinstance(merged.get("helpers"), list) else None
        if helpers is None:
            helpers = tree.get("helpers") if isinstance(tree.get("helpers"), list) else []
        return {
            "mode": mode,
            "lead": str(merged.get("lead") or tree.get("lead") or ""),
            "helpers": [str(item) for item in helpers],
            "roles": dict(merged.get("roles") or {}) if isinstance(merged.get("roles"), Mapping) else {},
            "tree": tree,
            "reported": True,
        }
    return {"mode": mode or "swarm_tasktree", "lead": "", "helpers": [],
            "roles": {}, "tree": {}, "reported": False}


def latest_run(data: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    """Newest run row from /runs, /tasks or the observability jobs list."""
    runs = data.get("runs")
    rows: Any = None
    if isinstance(runs, Mapping):
        rows = runs.get("runs")
    elif isinstance(runs, list):
        rows = runs
    if not isinstance(rows, list) or not rows:
        tasks = data.get("tasks")
        if isinstance(tasks, Mapping):
            rows = tasks.get("tasks")
    if not isinstance(rows, list) or not rows:
        obs = data.get("observability")
        if isinstance(obs, Mapping):
            rows = obs.get("jobs")
    if not isinstance(rows, list) or not rows:
        return None
    first = rows[0]
    return first if isinstance(first, Mapping) else None


def run_rows(data: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """All run rows the client can show, one representation."""
    for key, list_key in (("runs", "runs"), ("tasks", "tasks")):
        payload = data.get(key)
        if isinstance(payload, Mapping) and isinstance(payload.get(list_key), list):
            return [row for row in payload[list_key] if isinstance(row, dict)]
        if isinstance(payload, list):
            return [row for row in payload if isinstance(row, dict)]
    obs = data.get("observability")
    if isinstance(obs, Mapping) and isinstance(obs.get("jobs"), list):
        return [row for row in obs["jobs"] if isinstance(row, dict)]
    return []


def source_rows(data: Mapping[str, Any], query: str = "") -> List[Dict[str, Any]]:
    payload = data.get("sources")
    rows = payload.get("items") if isinstance(payload, Mapping) else None
    if not isinstance(rows, list):
        return []
    items = [row for row in rows if isinstance(row, dict)]
    return list(filtered_rows(items, query, ("id", "title", "url", "status", "kind")))


def source_patterns_rows(data: Mapping[str, Any]) -> List[Dict[str, Any]]:
    payload = data.get("source_patterns")
    rows = payload.get("items") if isinstance(payload, Mapping) else None
    if not isinstance(rows, list):
        return []
    return [row for row in rows if isinstance(row, dict)]


def review_rows(data: Mapping[str, Any], query: str = "") -> List[Dict[str, Any]]:
    payload = data.get("review_queue")
    if not isinstance(payload, Mapping):
        payload = data.get("review")
    rows = payload.get("items") if isinstance(payload, Mapping) else None
    if not isinstance(rows, list):
        return []
    items = [row for row in rows if isinstance(row, dict)]
    return list(filtered_rows(items, query, ("id", "ref", "title", "kind",
                                             "status", "task_id")))


def active_run(data: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    for row in run_rows(data):
        facts = status_facts(row.get("status"))
        if facts.get("active"):
            return row
    return None


def next_actions(data: Mapping[str, Any], contract: Optional[Mapping[str, Any]] = None) -> List[Dict[str, str]]:
    """Deterministic next-step suggestions; only measured signals qualify."""
    actions: List[Dict[str, str]] = []
    newest = latest_run(data)
    if newest is not None:
        state = canonical_status(newest.get("status"), contract)
        if state in ("interrupted", "failed"):
            actions.append({
                "label": "Resume last run",
                "source": "/api/v3/runs",
                "action": "resume_last_run",
                "task_id": str(newest.get("task_id") or newest.get("id") or ""),
            })
    review = data.get("review_queue")
    if review is None:
        review = data.get("review")
    if isinstance(review, Mapping):
        items = review.get("items")
        if isinstance(items, list) and items:
            actions.append({
                "label": "Review pending items",
                "source": "/api/v3/review/queue",
                "action": "open_review",
            })
    quality = data.get("quality_summary")
    if quality is None:
        quality = data.get("quality")
    if isinstance(quality, Mapping):
        failed = quality.get("failed")
        if isinstance(failed, (int, float)) and failed > 0:
            actions.append({
                "label": "Inspect failed checks",
                "source": "/api/v3/quality/summary",
                "action": "open_quality",
            })
    else:
        checks = data.get("quality_checks")
        if isinstance(checks, Mapping) and isinstance(checks.get("checks"), list):
            if any(str(row.get("status")).lower() in ("fail", "failed")
                   for row in checks["checks"] if isinstance(row, dict)):
                actions.append({
                    "label": "Inspect failed checks",
                    "source": "/api/v3/quality/checks",
                    "action": "open_quality",
                })
    return actions


def next_suggestion(data: Mapping[str, Any], contract: Optional[Mapping[str, Any]] = None) -> Optional[Dict[str, str]]:
    actions = next_actions(data, contract)
    return actions[0] if actions else None


# ---------------------------------------------------------------- composer


TOPOLOGY_CHOICES = ("", "complete", "mesh", "federated", "parallel_paths",
                    "ring", "star", "debate")


def composer_payload(task_text: str, mode: str = "", workspace: str = "",
                     source_ids: Optional[Sequence[str]] = None,
                     idempotency_key: str = "",
                     topology: str = "") -> Tuple[Optional[Dict[str, Any]], str]:
    """Validate and shape the exact ``POST /api/v3/run`` payload.

    Returns ``(payload, "")`` or ``(None, named_refusal)``. A blank task or an
    over-cap task is refused before any request; an explicit workspace must
    pass the same validator the service uses.
    """
    text = str(task_text or "").strip()
    if not text:
        return None, "invalid_request: task_description is required"
    if len(text) > TASK_DESCRIPTION_LIMIT:
        return None, ("invalid_request: task_description exceeds 20,000 characters")
    payload: Dict[str, Any] = {"task_description": text}
    mode_text = str(mode or "").strip()
    if mode_text:
        payload["mode"] = mode_text
    topology_text = str(topology or "").strip().lower().replace("-", "_")
    if topology_text and topology_text not in TOPOLOGY_CHOICES[1:]:
        return None, ("invalid_request: topology must be one of: %s"
                      % ", ".join(TOPOLOGY_CHOICES[1:]))
    if topology_text:
        payload["session_config"] = {"topology": topology_text}
    workspace_text = str(workspace or "").strip()
    if workspace_text:
        try:
            from adverge import workspace as workspace_binding
            validated = workspace_binding.validate_workspace_path(workspace_text)
        except Exception as exc:  # WorkspaceError / import boundary
            return None, "invalid_request: %s" % exc
        payload["workspace"] = str(validated)
    if source_ids:
        payload["source_ids"] = list(source_ids)
    if idempotency_key:
        payload["idempotency_key"] = str(idempotency_key)
    return payload, ""


def link_payload(raw_text: str, fetch: bool = False) -> Tuple[Optional[Dict[str, Any]], str]:
    """Shape POST /api/v3/sources/links payload from comma/space-separated URLs."""
    urls = [part.strip() for part in re.split(r"[,\s]+", str(raw_text or ""))
            if part.strip()]
    if not urls:
        return None, "invalid_request: at least one link URL is required"
    if len(urls) > 50:
        return None, "invalid_request: at most 50 links per batch"
    return {"urls": urls, "fetch": bool(fetch)}, ""


_ENGINE_ALIASES = {
    "llama.cpp": "llamacpp", "llama-cpp": "llamacpp",
    "llama_cpp": "llamacpp", "v-llm": "vllm",
    "ollama:": "ollama", "strata:": "strata",
}


def normalize_engine(engine: Any) -> str:
    name = str(engine or "").strip().lower()
    return _ENGINE_ALIASES.get(name, name).rstrip(":")


def local_engine_payload(report: Any, engine: str,
                         model: str) -> Tuple[Optional[Dict[str, Any]], str]:
    """Resolve POST /settings/providers/local-engines/use from discovery data."""
    name = normalize_engine(engine)
    model_id = str(model or "").strip()
    if not name or not model_id:
        return None, "invalid_request: engine and model are required"
    payload: Dict[str, Any] = {"engine": name, "model": model_id}
    rows = (report.get("engines") if isinstance(report, Mapping) else None)
    if not isinstance(rows, list) or not rows:
        return payload, ""
    row = next((item for item in rows if isinstance(item, Mapping)
                and str(item.get("engine") or "").lower() == name), None)
    if row is None:
        known = ", ".join(str(item.get("engine")) for item in rows
                          if isinstance(item, Mapping) and item.get("engine"))
        return None, "invalid_request: unknown engine %s (reported: %s)" % (name, known)
    if row.get("available") is False:
        return None, ("local_engine_unavailable: %s — %s" % (
            name, row.get("reason") or "not running"))
    base_url = str(row.get("base_url") or "").strip()
    if base_url:
        payload["base_url"] = base_url
    models = row.get("models") if isinstance(row.get("models"), list) else []
    if models and model_id not in [str(item) for item in models]:
        return None, ("invalid_request: model %s is not reported by %s "
                      "(choose %s)" % (model_id, name, ", ".join(str(m) for m in models[:5])))
    contexts = row.get("model_contexts") if isinstance(row.get("model_contexts"), Mapping) else {}
    if contexts.get(model_id) is not None:
        payload["context_window"] = contexts[model_id]
    return payload, ""


def advisory_artifact(result: Any,
                      requested_id: str = "") -> Tuple[Optional[Dict[str, Any]], str]:
    """Select one result artifact for /result/{task_id}/review*."""
    if not isinstance(result, Mapping):
        return None, "result_unavailable: /api/v3/result/{task_id} was not read"
    artifacts = result.get("artifacts")
    rows = [row for row in artifacts if isinstance(row, Mapping)] \
        if isinstance(artifacts, list) else []
    if not rows:
        return None, "result_unavailable: the result has no artifacts"
    wanted = str(requested_id or "").strip()
    if wanted:
        row = next((item for item in rows if str(item.get("id") or "") == wanted), None)
        if row is None:
            return None, "not_found: artifact %s is not in the result" % wanted
        return dict(row), ""
    figure = next((item for item in rows
                   if "svg" in item or "svg" in str(item.get("mime") or "")), None)
    return dict(figure or rows[0]), ""


def composer_mode_available(data: Mapping[str, Any], mode: str) -> Tuple[bool, str]:
    """Whether /modes reports *mode*; missing payload is not an accepted mode."""
    payload = data.get("modes")
    modes = payload.get("modes") if isinstance(payload, Mapping) else None
    if isinstance(modes, Mapping):
        names = list(modes)
    elif isinstance(modes, list):
        names = [str(row.get("id") or row) if isinstance(row, Mapping) else str(row)
                 for row in modes]
    else:
        names = []
    wanted = str(mode or "").strip()
    if not wanted:
        return True, ""
    if not names:
        return False, "mode unavailable: /api/v3/modes reported no modes"
    if wanted in names:
        return True, ""
    return False, "mode unavailable: %s is not in /api/v3/modes" % wanted


def submission_gate(data: Mapping[str, Any], task_text: str = "",
                    mode: str = "", workspace: str = "",
                    topology: str = "") -> Tuple[Optional[Dict[str, Any]], str]:
    """Refuse a second dispatch while a run is active; return attach suggestion."""
    active = active_run(data)
    if active is not None:
        task_id = str(active.get("task_id") or active.get("id") or "unknown")
        return None, ("active_run_lock: run %s is active; Esc then 5 Runs to "
                      "attach/follow (a second run is not dispatched)" % task_id)
    ok, reason = composer_mode_available(data, mode)
    if not ok:
        return None, reason
    return composer_payload(task_text, mode=mode, workspace=workspace,
                            topology=topology)


# ------------------------------------------------------------ event/channel


def push_bounded(rows: Optional[Sequence[Any]], item: Any,
                 limit: int = EVENT_RING_LIMIT) -> Tuple[List[Any], int]:
    """Append to a bounded ring; return ``(new_rows, dropped_count)``."""
    items = list(rows or [])
    items.append(item)
    dropped = max(0, len(items) - max(1, int(limit)))
    if dropped:
        items = items[-max(1, int(limit)):]
    return items, dropped


def parse_sse_data(line: str) -> Optional[Dict[str, Any]]:
    """Parse one ``data: {...}`` SSE line; heartbeats and blanks are ignored."""
    text = str(line or "").strip()
    if not text.startswith("data:"):
        return None
    raw = text[len("data:"):].strip()
    if not raw:
        return None
    try:
        payload = json.loads(raw)
    except ValueError:
        return {"type": "malformed", "raw": raw[:200]}
    if not isinstance(payload, dict):
        return {"type": "malformed", "raw": raw[:200]}
    if str(payload.get("type") or "") == "heartbeat":
        return None
    return payload


def stream_end_word(reason: str = "ended") -> str:
    """Words for an SSE end; never a failed-run word."""
    if reason == "unavailable":
        return "stream unavailable"
    if reason in ("401", "403", "404", "503"):
        return "stream unavailable"
    if reason == "service_unavailable":
        return "stream unavailable"
    if reason == "error":
        return "stream ended (read error)"
    return "stream ended"


def event_severity(event: Mapping[str, Any]) -> str:
    severity = str(event.get("severity") or "").lower()
    if severity in ("fail", "failed", "error", "ok", "warn", "info"):
        return "fail" if severity == "failed" else severity
    kind = str(event.get("kind") or event.get("type") or "").lower()
    if any(token in kind for token in ("fail", "error", "abort", "cancel", "blocked",
                                       "timeout", "denied", "lost", "exhausted")):
        return "fail"
    if any(token in kind for token in ("warn", "stale", "retry", "skip", "degraded",
                                       "partial", "interrupt", "missing", "queued")):
        return "warn"
    if any(token in kind for token in ("complete", "finish", "winner", "pass",
                                       "success", "saved", "added", "applied",
                                       "observed")):
        return "ok"
    return "info"


def activity_indicator(data: Mapping[str, Any], state: Optional[Mapping[str, Any]] = None) -> str:
    """Activity wording built from recorded events; never hidden reasoning."""
    events = list((state or {}).get("events") or [])
    reasoning = False
    for event in events[-200:]:
        if isinstance(event, Mapping):
            if any(key in event for key in ("reasoning", "thinking", "chain_of_thought")):
                reasoning = True
                break
        else:
            continue
    if events and reasoning:
        return "activity · thinking reported"
    if events:
        return "activity · %d event(s)" % len(events)
    active = active_run(data)
    if active is not None:
        word = status_word(active.get("status"))
        return "activity · %s (no events yet)" % word
    return "activity · idle"


# ----------------------------------------------------------------- key maps


#: Canonical ncurses key codes (Linux/BSD) mapped to the pure model's
#: directional codes, so terminals send real arrows rather than -1/ignore.
_CURSES_DIRECTIONAL = {259: -2, 258: -3, 260: -4, 261: -5}


def normalize_key(key: Any) -> Any:
    if isinstance(key, int):
        return _CURSES_DIRECTIONAL.get(key, key)
    text = str(key or "")
    if not text:
        return -1
    special = {
        "ESC": 27, "ESCAPE": 27, "ENTER": 10, "RETURN": 10, "TAB": 9,
        "BACKSPACE": 127, "UP": -2, "DOWN": -3, "LEFT": -4, "RIGHT": -5,
        "CTRL_A": 1, "CTRL_B": 2, "CTRL_C": 3, "CTRL_D": 4, "CTRL_E": 5,
        "CTRL_F": 6, "CTRL_J": 10, "CTRL_K": 11, "CTRL_L": 12, "CTRL_N": 14,
        "CTRL_O": 15, "CTRL_P": 16, "CTRL_R": 18, "CTRL_S": 19, "CTRL_T": 20,
        "CTRL_U": 21, "CTRL_V": 22, "CTRL_W": 23, "CTRL_Y": 25, "CTRL_Z": 26,
        "DELETE": 330, "PAGE_UP": 339, "PAGE_DOWN": 338,
        "HOME": 262, "END": 360, "RESIZE": 410,
    }
    return special.get(text.upper(), ord(text[0]))


def _action(name: str, **kwargs: Any) -> Dict[str, Any]:
    out: Dict[str, Any] = {"action": name}
    out.update(kwargs)
    return out


def key_action(key: Any, state: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """Pure key dispatch with the reviewed precedence rules.

    Overlay precedence: help > palette > provider > sanitation > confirmations
    > filter > Work composer > surface navigation. Provider overlay keys
    ``a k f s d b u`` and its ``s``/``S`` selection keep precedence over the
    global ``S`` stop action. ``S`` stops only from Overview/Work/Runs main
    panes and only after a confirmation line.
    """
    s = dict(state or {})
    code = normalize_key(key)
    raw = primitives.normalize_key(key)
    if isinstance(key, int) and 32 <= key < 127:
        raw = chr(key)
    view = int(s.get("view") or 0)
    selected = int(s.get("selected") or 0)
    overlay = str(s.get("overlay") or "")
    detail = str(s.get("detail") or "")
    confirm = str(s.get("confirm") or "")
    filter_mode = bool(s.get("filter_mode"))
    composer_open = bool(s.get("composer_open"))
    composer_confirm = bool(s.get("composer_confirm"))
    prompt_mode = bool(s.get("prompt_mode"))
    focus = str(s.get("composer_focus") or "task")

    # Approval overlay captures a redacted numbered decision with Tab preview.
    if overlay == "approval":
        prompt = approval_prompt_from_state(s)
        approval_key = raw if isinstance(key, int) and 32 <= key < 127 else key
        result, payload = prompt.handle_key(approval_key)
        if result == "decision":
            choice, reason = payload
            return _action("approval_decision", choice=str(choice or "deny"),
                           reason=str(reason or ""))
        if result in ("prompt", "preview", "feedback"):
            return _action("approval_update", selected=prompt.selected,
                           feedback_mode=prompt.feedback_mode,
                           feedback=prompt.feedback,
                           preview_visible=prompt.preview_visible,
                           preview=prompt.preview if prompt.preview_visible else "")
        return _action("ignore")

    # @ completion popup: filter candidates and insert on Tab/Enter.
    if overlay == "completion":
        if code == 27:
            return _action("close_overlay")
        if raw in ("UP", "DOWN"):
            return _action("completion_move", delta=-1 if raw == "UP" else 1)
        if raw in ("TAB", "ENTER"):
            return _action("completion_accept")
        if raw == "BACKSPACE":
            return _action("completion_backspace")
        if len(raw) == 1 and raw.isprintable():
            return _action("completion_char", char=raw)
        return _action("ignore")

    # Context and transcript overlays (read-only; scrollback/copy keys).
    if overlay in ("context", "transcript"):
        if raw == "CTRL_O" and overlay == "transcript":
            return _action("close_overlay")
        if code == 27:
            return _action("close_overlay")
        if code in (ord("q"), ord("Q")):
            return _action("quit")
        if overlay == "context":
            if raw in ("DOWN", "j"):
                return _action("overlay_scroll", delta=1)
            if raw in ("UP", "k"):
                return _action("overlay_scroll", delta=-1)
            if raw == "PAGE_DOWN":
                return _action("overlay_scroll", delta=10)
            if raw == "PAGE_UP":
                return _action("overlay_scroll", delta=-10)
            if raw == "g":
                return _action("overlay_scroll", top=True)
            if raw == "G":
                return _action("overlay_scroll", bottom=True)
            return _action("ignore")
        if raw in ("DOWN", "j"):
            return _action("scroll_transcript", delta=-1)
        if raw in ("UP", "k"):
            return _action("scroll_transcript", delta=1)
        if raw == "PAGE_DOWN":
            return _action("scroll_transcript", delta=-10)
        if raw == "PAGE_UP":
            return _action("scroll_transcript", delta=10)
        if raw == "g":
            return _action("transcript_top")
        if raw == "G":
            return _action("transcript_bottom")
        if raw in ("y", "c"):
            return _action("copy_transcript")
        if code in (ord("r"), ord("R")):
            return _action("refresh")
        return _action("ignore")

    # Help overlay: ? and Esc close; q still quits; everything else ignored.
    if overlay == "help":
        if code in (27, ord("?")):
            return _action("close_overlay")
        if code in (ord("q"), ord("Q")):
            return _action("quit")
        return _action("ignore")

    # Command palette captures printable input and arrows/Enter/Esc.
    if overlay == "palette":
        if code == 27:
            return _action("close_overlay")
        if code in (-2, -3):  # curses UP/DOWN
            return _action("palette_move", delta=-1 if code == -2 else 1)
        if code in (10, 13):
            return _action("palette_run")
        if code in (8, 127):
            return _action("palette_backspace")
        if 32 <= code < 127:
            return _action("palette_char", char=chr(code))
        return _action("ignore")

    # Provider overlay keeps all its existing keys first.
    if view == 1:
        if code in (27, ord("p"), ord("P")):
            return _action("toggle_providers")
        if code in (ord("q"), ord("Q")):
            return _action("quit")
        if code in (ord("r"), ord("R")):
            return _action("refresh")
        if code in (ord("a"), ord("A")):
            return _action("provider", op="add")
        if code in (ord("k"), ord("K")):
            return _action("provider", op="key")
        if code in (ord("d"), ord("D")):
            return _action("provider", op="delete")
        if code in (ord("f"), ord("F")):
            return _action("provider", op="fetch")
        if code in (ord("s"), ord("S")):
            return _action("provider", op="select")
        if code in (ord("b"), ord("B")):
            return _action("provider", op="bind")
        if code in (ord("u"), ord("U")):
            return _action("provider", op="unbind")
        if code == -2:
            return _action("provider_move", delta=-1)
        if code == -3:
            return _action("provider_move", delta=1)
        return _action("ignore")

    # Sanitation overlay is read-only: c/Esc close, r rescan, p providers, 1-8 leave.
    if view == 2:
        if code in (27, ord("c"), ord("C")):
            return _action("close_sanitize")
        if code in (ord("q"), ord("Q")):
            return _action("quit")
        if code in (ord("p"), ord("P")):
            return _action("toggle_providers")
        if code in (ord("r"), ord("R")):
            return _action("refresh", rescan_sanitize=True)
        if ord("1") <= code <= ord("8"):
            return _action("surface", surface=code - ord("1"))
        return _action("ignore")

    # Stop / action confirmations.
    if confirm == "stop":
        if code in (ord("y"), ord("Y")):
            return _action("stop_confirmed", task_id=str(s.get("confirm_task_id") or ""))
        if code in (ord("n"), ord("N"), 27):
            return _action("stop_cancelled")
        return _action("ignore")

    # Global help/palette/transcript shortcuts before text capture.
    if code == ord("?"):
        return _action("open_help")
    if code == ord(":"):
        return _action("open_palette")
    if raw == "CTRL_O":
        return _action("toggle_transcript")

    # Filter capture.
    if filter_mode:
        if code == 27:
            return _action("filter_clear")
        if code in (10, 13):
            return _action("filter_done")
        if code in (8, 127):
            return _action("filter_backspace")
        if 32 <= code < 127:
            return _action("filter_char", char=chr(code))
        return _action("ignore")

    # Work composer capture: readline-style LineEditor grammar with history,
    # undo, paste collapse/expand and multiline (Ctrl-J / Alt-Enter).
    if selected == 1 and composer_open:
        if raw == "CTRL_C":
            return _action("quit")
        if raw == "ESC":
            if composer_confirm:
                return _action("composer_cancel_confirm")
            return _action("composer_cancel")
        if raw == "TAB":
            if s.get("suggestion") and not str(s.get("composer_text") or "").strip():
                return _action("accept_suggestion")
            order = ("task", "mode", "topology", "workspace")
            nxt = order[(order.index(focus) + 1) % len(order)] if focus in order else "task"
            return _action("composer_focus", focus=nxt)
        if raw in ("ENTER",):
            if composer_confirm:
                return _action("composer_submit")
            return _action("composer_plan")
        if raw in ("SHIFT_ENTER", "ALT_ENTER", "CTRL_J"):
            return _action("composer_newline")
        if raw == "BACKSPACE":
            return _action("composer_backspace")
        if raw in ("DELETE", "CTRL_D"):
            return _action("composer_line", op="delete")
        if raw in ("HOME", "CTRL_A"):
            return _action("composer_line", op="home")
        if raw in ("END", "CTRL_E"):
            return _action("composer_line", op="end")
        if raw == "CTRL_W":
            return _action("composer_line", op="kill_prev_word")
        if raw == "ALT_D":
            return _action("composer_line", op="kill_next_word")
        if raw == "CTRL_K":
            return _action("composer_line", op="kill_end")
        if raw == "CTRL_U":
            return _action("composer_line", op="kill_start")
        if raw == "CTRL_Y":
            return _action("composer_line", op="yank")
        if raw == "CTRL_Z":
            return _action("composer_line", op="undo")
        if raw == "ALT_Z":
            return _action("composer_line", op="redo")
        if raw == "ALT_B":
            return _action("composer_line", op="word_left")
        if raw == "ALT_F":
            return _action("composer_line", op="word_right")
        if raw == "CTRL_T":
            return _action("composer_expand_paste")
        if raw in ("UP", "DOWN"):
            if focus == "mode":
                return _action("composer_mode", delta=-1 if raw == "UP" else 1)
            if focus == "topology":
                return _action("composer_topology", delta=-1 if raw == "UP" else 1)
            return _action("composer_history",
                           delta=-1 if raw == "UP" else 1)
        if raw in ("LEFT", "RIGHT"):
            if focus == "mode":
                return _action("composer_mode", delta=-1 if raw == "LEFT" else 1)
            if focus == "topology":
                return _action("composer_topology", delta=-1 if raw == "LEFT" else 1)
            if focus == "task":
                return _action("composer_line",
                               op="cursor_left" if raw == "LEFT" else "cursor_right")
            return _action("ignore")
        if raw == "/" and focus == "task" and not str(s.get("composer_text") or "").strip():
            return _action("open_palette", query="/")
        if raw == "@" and focus == "task":
            return _action("composer_complete")
        if isinstance(key, str) and len(key) > 1 and (
                "\n" in key or key.startswith("\x1b[200~")):
            text = key.replace("\x1b[200~", "").replace("\x1b[201~", "")
            return _action("composer_paste", text=text, focus=focus)
        if len(raw) == 1 and raw.isprintable():
            return _action("composer_char", char=raw, focus=focus)
        if 32 <= code < 127:
            return _action("composer_char", char=chr(code), focus=focus)
        return _action("ignore")

    # Prompt-first mode: typing from any surface starts the Work composer;
    # legacy single-letter surface shortcuts remain palette commands.
    if prompt_mode:
        if raw == "CTRL_C":
            return _action("quit")
        if raw == "ESC":
            return _action("close_detail") if detail else _action("ignore")
        if raw == "/" and not str(s.get("composer_text") or "").strip():
            return _action("open_palette", query="/")
        if isinstance(raw, str) and len(raw) == 1 and raw.isprintable():
            return _action("prompt_start", char=raw)

    # Global surface and overlay keys.
    if raw == "CTRL_K" or code == 11:
        return _action("open_palette")
    if code in (ord("q"), ord("Q")):
        return _action("quit")
    if code in (ord("r"), ord("R")):
        return _action("refresh")
    if ord("1") <= code <= ord("8"):
        return _action("surface", surface=code - ord("1"))
    if code in (ord("p"), ord("P")):
        return _action("toggle_providers")
    if code in (ord("c"), ord("C")):
        if selected == 2:
            return _action("open_sanitize")
        return _action("message",
                       text="Select Sources (3), then c, for the sanitation check.")
    if code == ord("i"):
        return _action("toggle_drawer")
    if code == ord("f"):
        return _action("toggle_follow")
    if code == ord("F"):
        return _action("toggle_fullscreen")
    if code == ord("m"):
        return _action("cycle_permission")
    if code == ord("g"):
        return _action("row_edge", edge="top")
    if code == ord("G"):
        return _action("row_edge", edge="bottom")
    if code == ord("S"):
        if selected not in (0, 1, 4):
            return _action("ignore")
        return _action("stop_request", surface=selected,
                       task_id=str(s.get("selected_run_id") or ""),
                       status=str(s.get("selected_run_status") or ""))
    if code == ord("/"):
        return _action("filter_start")
    if code == 27:
        if detail:
            return _action("close_detail")
        return _action("quit")
    if raw == "PAGE_UP":
        return _action("move", delta=-10)
    if raw == "PAGE_DOWN":
        return _action("move", delta=10)
    if code in (-2, -3, ord("j"), ord("k")):
        if code in (-2, ord("k")):
            return _action("move", delta=-1)
        return _action("move", delta=1)
    if code == 9:
        if selected == 1:
            if s.get("suggestion"):
                return _action("accept_suggestion")
            return _action("composer_open")
        if selected == 2 and detail == "source":
            return _action("cycle_pattern")
        if selected == 4:
            return _action("cycle_activity_tab")
        if selected == 5:
            return _action("cycle_quality_tab")
        return _action("ignore")
    if code in (10, 13):
        if selected == 1:
            return _action("composer_open")
        if detail:
            return _action("open_detail")
        return _action("open_detail")
    if code in (ord("a"), ord("A")) and selected == 3:
        return _action("review_decision")
    if code in (ord("b"), ord("B")) and selected == 6:
        return _action("budget_edit")
    if code in (ord("a"), ord("A")) and selected == 2 and not detail:
        return _action("source_add")
    if code in (ord("d"), ord("D")) and selected == 2 and not detail:
        return _action("source_delete")
    if code == ord("l") and selected == 2 and not detail:
        return _action("source_add_link")
    if code == ord("u") and selected == 2 and not detail:
        return _action("source_upload_file")
    if code == ord("t") and selected == 2 and detail == "source":
        return _action("promote_pattern")
    if code == ord("v") and (selected == 4
                             or (selected == 3 and detail == "review")):
        return _action("advisory_review")
    if code == ord("e") and selected == 7:
        return _action("local_engine_use")
    return _action("ignore")


# --------------------------------------------------------------- palette


PALETTE_COMMANDS: Tuple[Tuple[str, Dict[str, Any]], ...] = (
    ("Refresh now", {"action": "refresh"}),
    ("Overview", {"action": "surface", "surface": 0}),
    ("Work composer", {"action": "surface", "surface": 1}),
    ("Settings: providers", {"action": "toggle_providers"}),
    ("Sources", {"action": "surface", "surface": 2}),
    ("Sources: sanitation check", {"action": "open_sanitize"}),
    ("Sources: add text", {"action": "source_add"}),
    ("Sources: add link", {"action": "source_add_link"}),
    ("Sources: upload file", {"action": "source_upload_file"}),
    ("Sources: promote selected pattern", {"action": "promote_pattern"}),
    ("Review queue", {"action": "surface", "surface": 3}),
    ("Runs and activity", {"action": "surface", "surface": 4}),
    ("Runs: advisory artifact review", {"action": "advisory_review"}),
    ("Quality checks", {"action": "surface", "surface": 5}),
    ("Cost and budget", {"action": "surface", "surface": 6}),
    ("Settings", {"action": "surface", "surface": 7}),
    ("Settings: use local engine", {"action": "local_engine_use"}),
    ("Stop selected run", {"action": "stop_request"}),
    ("Reconnect event stream", {"action": "reconnect_stream"}),
    ("/help — key legend and commands", {"action": "open_help"}),
    ("/runs — Runs and activity", {"action": "surface", "surface": 4}),
    ("/sources — Sources and workspace", {"action": "surface", "surface": 2}),
    ("/review — Review queue", {"action": "surface", "surface": 3}),
    ("/quality — Quality checks", {"action": "surface", "surface": 5}),
    ("/cost — Cost and budget", {"action": "surface", "surface": 6}),
    ("/settings — Settings", {"action": "surface", "surface": 7}),
    ("/settings providers — provider overlay", {"action": "toggle_providers"}),
    ("/quit — quit client", {"action": "quit"}),
    ("/context — context usage & compaction panel", {"action": "open_context"}),
    ("/status — session journal status/replay", {"action": "session_replay"}),
    ("/resume — replay/resume the session journal", {"action": "session_replay"}),
    ("/clear — archive the journal and rollover", {"action": "session_clear"}),
    ("/session replay — replay/resume the session journal", {"action": "session_replay"}),
    ("/session fork — copy the current session", {"action": "session_fork"}),
    ("/session rewind — drop the newest journal event", {"action": "session_rewind"}),
    ("/session clear — archive the journal and rollover", {"action": "session_clear"}),
    ("/transcript — transcript/detail overlay (Ctrl-O)", {"action": "toggle_transcript"}),
    ("/copy — copy the transcript via OSC52", {"action": "copy_transcript"}),
    ("/copy-run — copy the selected run id via OSC52", {"action": "copy_selected"}),
    ("Permissions: cycle mode (read_only/confirm/auto_safe)",
     {"action": "cycle_permission"}),
    ("Fullscreen toggle (F)", {"action": "toggle_fullscreen"}),
    ("Attention cues: toggle bell/notification", {"action": "toggle_attention"}),
    ("Toggle help", {"action": "open_help"}),
    ("Quit", {"action": "quit"}),
)


def palette_rows(query: str = "") -> List[Tuple[str, Dict[str, Any]]]:
    needle = str(query or "").strip().lower()
    if not needle:
        return list(PALETTE_COMMANDS)
    return [(label, action) for label, action in PALETTE_COMMANDS
            if needle in label.lower()]


# --------------------------------------------------------- surface helpers


def filtered_rows(rows: Iterable[Mapping[str, Any]], query: str,
                  fields: Sequence[str] = ("task_id", "id", "mode", "status",
                                           "title", "url", "name")) -> List[Mapping[str, Any]]:
    needle = str(query or "").strip().lower()
    out = []
    for row in rows:
        if not needle:
            out.append(row)
            continue
        if any(needle in str(row.get(field) or "").lower() for field in fields):
            out.append(row)
    return out


def context_field_status(data: Mapping[str, Any]) -> str:
    """Only from GET /config or /config/effective; absent is ``unknown``."""
    config = data.get("config")
    if isinstance(config, Mapping):
        block = config.get("context_field")
        if isinstance(block, Mapping):
            enabled = bool(block.get("enabled", False))
            wells = block.get("max_wells")
            recall = block.get("recall_k")
            if enabled:
                return "context_field enabled (wells %s, recall %s)" % (
                    wells if wells is not None else "—",
                    recall if recall is not None else "—")
            return "context_field disabled"
    effective = data.get("config_effective")
    if isinstance(effective, Mapping):
        values = effective.get("values")
        if isinstance(values, Mapping) and "context_field" in values:
            block = values.get("context_field")
            if isinstance(block, Mapping):
                return ("context_field %s" % ("enabled" if block.get("enabled")
                                               else "disabled"))
    return "unknown"


def selected_run(data: Mapping[str, Any], state: Optional[Mapping[str, Any]] = None) -> Optional[Dict[str, Any]]:
    rows = run_rows(data)
    query = str((state or {}).get("filter_text") or "")
    if query.strip():
        rows = list(filtered_rows(rows, query, ("task_id", "id", "mode", "status")))
    chosen_id = str((state or {}).get("selected_run_id") or "")
    if chosen_id:
        for row in rows:
            if str(row.get("task_id") or row.get("id") or "") == chosen_id:
                return row
    index = int((state or {}).get("row") or 0)
    if 0 <= index < len(rows):
        return rows[index]
    return rows[0] if rows else None


def update_state_for_key(state: Dict[str, Any], key: Any, data: Mapping[str, Any]) -> Dict[str, Any]:
    """Apply a key to mutable state and return the action for the loop.

    This is the deterministic part of the interactive loop: selection, overlay
    toggles, composer text, filter text and confirmations. Network writes are
    performed by :mod:`adverge.tui` when the returned action asks for one.
    """
    suggestion = next_suggestion(data)
    view_state = dict(state)
    view_state["suggestion"] = suggestion["label"] if suggestion else ""
    rows = run_rows(data)
    if rows and not state.get("selected_run_id"):
        selected_row = rows[min(int(state.get("row") or 0), len(rows) - 1)]
        view_state["selected_run_id"] = str(selected_row.get("task_id")
                                          or selected_row.get("id") or "")
        view_state["selected_run_status"] = str(selected_row.get("status") or "")
    action = key_action(key, view_state)
    kind = action["action"]
    state["message"] = ""

    def _refresh_run_selection() -> None:
        rows_now = run_rows(data)
        if not rows_now:
            state["selected_run_id"] = ""
            state["selected_run_status"] = ""
            state["row"] = 0
            return
        index = max(0, min(int(state.get("row") or 0), len(rows_now) - 1))
        state["row"] = index
        row = rows_now[index]
        state["selected_run_id"] = str(row.get("task_id") or row.get("id") or "")
        state["selected_run_status"] = str(row.get("status") or "")

    if kind == "open_overlay" or kind == "close_overlay":
        if kind == "close_overlay":
            state["overlay"] = ""
            state["palette_query"] = ""
            state["palette_index"] = 0
        return action
    if kind == "open_help":
        state["overlay"] = "help"
        state["detail"] = ""
        return action
    if kind == "open_palette":
        state["overlay"] = "palette"
        state["palette_query"] = str(action.get("query") or "")
        state["palette_index"] = 0
        return action
    if kind == "open_context":
        state["overlay"] = "context"
        state["overlay_scroll"] = 0
        return action
    if kind == "toggle_transcript":
        if state.get("overlay") == "transcript":
            state["overlay"] = ""
            return _action("close_overlay")
        state["overlay"] = "transcript"
        state["transcript_scroll"] = 0
        return action
    if kind == "scroll_transcript":
        current = int(state.get("transcript_scroll") or 0)
        state["transcript_scroll"] = max(0, current + int(action.get("delta") or 0))
        return _action("ignore")
    if kind == "transcript_top":
        state["transcript_scroll"] = 10 ** 9
        return _action("ignore")
    if kind == "transcript_bottom":
        state["transcript_scroll"] = 0
        return _action("ignore")
    if kind == "overlay_scroll":
        if action.get("top"):
            state["overlay_scroll"] = 0
        elif action.get("bottom"):
            state["overlay_scroll"] = 10 ** 9
        else:
            state["overlay_scroll"] = max(
                0, int(state.get("overlay_scroll") or 0)
                + int(action.get("delta") or 0))
        return _action("ignore")
    if kind == "copy_transcript":
        return action
    if kind == "copy_selected":
        return action
    if kind == "composer_complete":
        editor = composer_editor(state)
        editor.insert("@")
        _sync_composer(state, editor)
        state["completion_pos"] = editor.cursor
        state["completion_query"] = ""
        state["completion_index"] = 0
        state["overlay"] = "completion"
        state["composer_confirm"] = False
        return _action("ignore")
    if kind == "completion_char":
        state["completion_query"] = str(state.get("completion_query") or "") + str(
            action.get("char") or "")
        state["completion_index"] = 0
        return _action("ignore")
    if kind == "completion_backspace":
        query = str(state.get("completion_query") or "")
        if query:
            state["completion_query"] = query[:-1]
            state["completion_index"] = 0
        else:
            state["overlay"] = ""
        return _action("ignore")
    if kind == "completion_move":
        matches = composer_completions(
            data, str(state.get("completion_query") or ""))
        index = int(state.get("completion_index") or 0) + int(
            action.get("delta") or 0)
        state["completion_index"] = max(0, min(index, max(0, len(matches) - 1)))
        return _action("ignore")
    if kind == "completion_accept":
        matches = composer_completions(
            data, str(state.get("completion_query") or ""))
        if not matches:
            state["overlay"] = ""
            state["message"] = "No @ completion matches."
            return _action("ignore")
        index = max(0, min(int(state.get("completion_index") or 0), len(matches) - 1))
        chosen = matches[index]
        editor = composer_editor(state)
        pos = int(state.get("completion_pos") or editor.cursor)
        start = max(0, pos - 1)
        editor.snapshot()
        editor.text = editor.text[:start] + chosen + editor.text[editor.cursor:]
        editor.cursor = start + len(chosen)
        _sync_composer(state, editor)
        state["overlay"] = ""
        state["completion_query"] = ""
        state["completion_index"] = 0
        state["composer_confirm"] = False
        state["message"] = "Completion inserted: %s" % chosen
        return _action("ignore")
    if kind == "approval_update":
        payload = dict(state.get("approval") or {})
        payload["selected"] = int(action.get("selected") or 0)
        payload["feedback_mode"] = bool(action.get("feedback_mode"))
        payload["feedback"] = str(action.get("feedback") or "")
        payload["preview_visible"] = bool(action.get("preview_visible"))
        if action.get("preview"):
            payload["preview"] = str(action.get("preview"))
        state["approval"] = payload
        return _action("ignore")
    if kind == "approval_decision":
        return action
    if kind == "cycle_permission":
        mode = cycle_permission_mode(state)
        state["message"] = "Permission mode: %s." % mode
        return _action("cycle_permission", mode=mode)
    if kind == "toggle_fullscreen":
        state["fullscreen"] = not bool(state.get("fullscreen"))
        return _action("toggle_fullscreen", fullscreen=state["fullscreen"])
    if kind == "toggle_attention":
        state["attention"] = not bool(state.get("attention"))
        state["message"] = "Attention cues %s." % (
            "on" if state["attention"] else "off")
        return _action("toggle_attention", enabled=state["attention"])
    if kind == "palette_char":
        state["palette_query"] = str(state.get("palette_query") or "") + action.get("char", "")
        state["palette_index"] = 0
        return _action("ignore")
    if kind == "palette_backspace":
        state["palette_query"] = str(state.get("palette_query") or "")[:-1]
        state["palette_index"] = 0
        return _action("ignore")
    if kind == "palette_move":
        matches = palette_rows(str(state.get("palette_query") or ""))
        index = int(state.get("palette_index") or 0) + int(action.get("delta") or 0)
        state["palette_index"] = max(0, min(index, max(0, len(matches) - 1)))
        return _action("ignore")
    if kind == "palette_run":
        matches = palette_rows(str(state.get("palette_query") or ""))
        index = int(state.get("palette_index") or 0)
        state["overlay"] = ""
        state["palette_query"] = ""
        if not matches:
            state["message"] = "No matching command."
            return _action("ignore")
        action = dict(matches[max(0, min(index, len(matches) - 1))][1])
        kind = action["action"]
    if kind == "open_help":
        state["overlay"] = "help"
        state["detail"] = ""
        return action
    if kind == "open_context":
        state["overlay"] = "context"
        state["overlay_scroll"] = 0
        return action
    if kind == "toggle_transcript":
        state["overlay"] = "transcript"
        state["transcript_scroll"] = 0
        return action
    if kind == "cycle_permission":
        mode = cycle_permission_mode(state)
        state["message"] = "Permission mode: %s." % mode
        return _action("cycle_permission", mode=mode)
    if kind == "toggle_fullscreen":
        state["fullscreen"] = not bool(state.get("fullscreen"))
        return _action("toggle_fullscreen", fullscreen=state["fullscreen"])
    if kind == "toggle_attention":
        state["attention"] = not bool(state.get("attention"))
        state["message"] = "Attention cues %s." % (
            "on" if state["attention"] else "off")
        return _action("toggle_attention", enabled=state["attention"])
    if kind in ("copy_transcript", "copy_selected", "session_replay",
                "session_fork", "session_rewind", "session_clear"):
        return action
    if kind == "surface":
        state["selected"] = int(action["surface"])
        state["view"] = 0
        state["detail"] = ""
        state["row"] = 0
        state["pattern_row"] = 0
        state["overlay"] = ""
        state["filter_text"] = ""
        state["filter_mode"] = False
        state["composer_open"] = (int(action["surface"]) == 1)
        state["composer_confirm"] = False
        if int(action["surface"]) == 4:
            _refresh_run_selection()
        return action
    if kind == "toggle_providers":
        state["view"] = 0 if int(state.get("view") or 0) == 1 else 1
        state["provider_selection"] = 0
        state["detail"] = ""
        return action
    if kind == "open_sanitize":
        if int(state.get("selected") or 0) != 2:
            state["message"] = "Select Sources (3), then c, for the sanitation check."
            return _action("ignore")
        state["view"] = 2
        return action
    if kind == "close_sanitize":
        state["view"] = 0
        return _action("refresh", rescan_sanitize=True)
    if kind == "open_detail":
        selected = int(state.get("selected") or 0)
        if selected == 1:
            state["composer_open"] = True
            return _action("ignore")
        if selected == 4:
            state["detail"] = "run"
            return action
        if selected == 3:
            state["detail"] = "review"
            return action
        if selected == 2:
            state["detail"] = "source"
            state["pattern_row"] = 0
            return action
        state["detail"] = "item"
        return action
    if kind == "close_detail":
        state["detail"] = ""
        state["pattern_row"] = 0
        return action
    if kind == "row_edge":
        selected = int(state.get("selected") or 0)
        edge = str(action.get("edge") or "top")
        if selected == 4:
            rows_now = filtered_rows(rows, str(state.get("filter_text") or ""))
        elif selected == 2:
            rows_now = source_rows(data, str(state.get("filter_text") or ""))
        elif selected == 3:
            rows_now = review_rows(data, str(state.get("filter_text") or ""))
        else:
            rows_now = []
        state["row"] = 0 if edge == "top" or not rows_now else len(rows_now) - 1
        if selected == 2:
            state["pattern_row"] = 0
        if selected == 4 and rows_now:
            row = rows_now[state["row"]]
            state["selected_run_id"] = str(row.get("task_id") or row.get("id") or "")
            state["selected_run_status"] = str(row.get("status") or "")
            return _action("load_run_detail", task_id=state["selected_run_id"])
        return _action("ignore")
    if kind == "move":
        selected = int(state.get("selected") or 0)
        if selected == 4:
            rows_now = filtered_rows(rows, str(state.get("filter_text") or ""))
            count = len(rows_now)
            if count:
                state["row"] = max(0, min(int(state.get("row") or 0) + action["delta"],
                                         count - 1))
                row = rows_now[state["row"]]
                state["selected_run_id"] = str(row.get("task_id") or row.get("id") or "")
                state["selected_run_status"] = str(row.get("status") or "")
                return _action("load_run_detail", task_id=state["selected_run_id"])
        elif selected in (2, 3):
            query = str(state.get("filter_text") or "")
            rows_now = (source_rows(data, query) if selected == 2
                        else review_rows(data, query))
            count = len(rows_now)
            state["row"] = max(0, min(int(state.get("row") or 0) + action["delta"],
                                      max(0, count - 1)))
            if selected == 2:
                state["pattern_row"] = 0
        else:
            state["row"] = max(0, int(state.get("row") or 0) + action["delta"])
        return action
    if kind == "filter_start":
        state["filter_mode"] = True
        return action
    if kind == "filter_clear":
        state["filter_mode"] = False
        state["filter_text"] = ""
        state["row"] = 0
        if int(state.get("selected") or 0) == 4:
            _refresh_run_selection()
        return action
    if kind == "filter_done":
        state["filter_mode"] = False
        return action
    if kind == "filter_char":
        state["filter_text"] = str(state.get("filter_text") or "") + action.get("char", "")
        state["row"] = 0
        if int(state.get("selected") or 0) == 4:
            rows_now = filtered_rows(rows, str(state.get("filter_text") or ""))
            if rows_now:
                row = rows_now[0]
                state["selected_run_id"] = str(row.get("task_id") or row.get("id") or "")
                state["selected_run_status"] = str(row.get("status") or "")
        return action
    if kind == "filter_backspace":
        state["filter_text"] = str(state.get("filter_text") or "")[:-1]
        state["row"] = 0
        if int(state.get("selected") or 0) == 4:
            rows_now = filtered_rows(rows, str(state.get("filter_text") or ""))
            if rows_now:
                row = rows_now[0]
                state["selected_run_id"] = str(row.get("task_id") or row.get("id") or "")
                state["selected_run_status"] = str(row.get("status") or "")
        return action
    if kind == "toggle_drawer":
        state["drawer"] = not bool(state.get("drawer"))
        return action
    if kind == "toggle_follow":
        state["follow"] = not bool(state.get("follow", True))
        return action
    if kind == "cycle_activity_tab":
        tabs = list(ACTIVITY_TABS)
        current = str(state.get("activity_tab") or "trace")
        state["activity_tab"] = tabs[(tabs.index(current) + 1) % len(tabs)] if current in tabs else "trace"
        return action
    if kind == "cycle_quality_tab":
        tabs = ("summary", "checks", "invariants", "trend", "blind-spots",
                "calibration", "ablation")
        current = str(state.get("quality_tab") or "summary")
        state["quality_tab"] = tabs[(tabs.index(current) + 1) % len(tabs)] if current in tabs else "summary"
        return action
    if kind == "cycle_pattern":
        items = source_patterns_rows(data)
        if not items:
            state["message"] = "No extracted patterns are loaded for this source."
            return _action("ignore")
        state["pattern_row"] = (int(state.get("pattern_row") or 0) + 1) % len(items)
        return _action("ignore")
    if kind == "promote_pattern":
        if int(state.get("selected") or 0) != 2 or state.get("detail") != "source":
            state["message"] = "Open a source detail first, then select a pattern."
            return _action("ignore")
        sources = source_rows(data, str(state.get("filter_text") or ""))
        if not sources:
            state["message"] = "No source is selected."
            return _action("ignore")
        index = max(0, min(int(state.get("row") or 0), len(sources) - 1))
        source_id = str(sources[index].get("id") or "")
        items = source_patterns_rows(data)
        if not source_id or not items:
            state["message"] = "No extracted pattern is available to promote."
            return _action("ignore")
        pattern_index = max(0, min(int(state.get("pattern_row") or 0), len(items) - 1))
        pattern_id = str(items[pattern_index].get("id") or "")
        if not pattern_id:
            state["message"] = "The selected pattern has no id."
            return _action("ignore")
        return _action("promote_pattern", source_id=source_id, pattern_id=pattern_id)
    if kind == "prompt_start":
        char = str(action.get("char") or "")
        state["selected"] = 1
        state["view"] = 0
        state["detail"] = ""
        state["overlay"] = ""
        state["composer_open"] = True
        state["composer_focus"] = "task"
        state["composer_confirm"] = False
        if char:
            editor = composer_editor(state)
            editor.insert(char)
            _sync_composer(state, editor)
        return _action("ignore")
    if kind == "composer_open":
        state["composer_open"] = True
        state["composer_focus"] = "task"
        return action
    if kind == "composer_cancel":
        state["composer_open"] = False
        state["composer_confirm"] = False
        state["composer_focus"] = "task"
        return action
    if kind == "composer_plan":
        editor = composer_editor(state)
        text = editor.expanded_text().strip()
        _sync_composer(state, editor)
        if not text:
            state["message"] = "invalid_request: task_description is required"
            return _action("ignore")
        state["composer_confirm"] = True
        return action
    if kind == "composer_submit":
        editor = composer_editor(state)
        expanded = editor.expanded_text()
        editor.text = expanded
        editor.cursor = len(expanded)
        editor.remember_history()
        _sync_composer(state, editor)
        state["composer_confirm"] = False
        return action
    if kind == "composer_cancel_confirm":
        state["composer_confirm"] = False
        return action
    if kind == "accept_suggestion":
        suggestion = next_suggestion(data)
        if suggestion:
            state["composer_text"] = suggestion["label"]
            state["composer_cursor"] = len(suggestion["label"])
            state.pop("_editor", None)
            state["composer_open"] = True
            state["composer_focus"] = "task"
            state["message"] = "Suggestion accepted from %s; edit or press Enter to review." % suggestion["source"]
        return action
    if kind == "composer_char":
        focus = str(action.get("focus") or "task")
        char = str(action.get("char") or "")
        if focus == "task":
            editor = composer_editor(state)
            editor.insert(char)
            _sync_composer(state, editor)
        else:
            key_name = {"mode": "composer_mode", "topology": "composer_topology",
                        "workspace": "composer_workspace"}.get(focus, "composer_text")
            state[key_name] = str(state.get(key_name) or "") + char
        state["composer_confirm"] = False
        return action
    if kind == "composer_backspace":
        focus = str(state.get("composer_focus") or "task")
        if focus == "task":
            editor = composer_editor(state)
            editor.backspace()
            _sync_composer(state, editor)
        else:
            key_name = {"mode": "composer_mode", "topology": "composer_topology",
                        "workspace": "composer_workspace"}.get(focus, "composer_text")
            state[key_name] = str(state.get(key_name) or "")[:-1]
        state["composer_confirm"] = False
        return action
    if kind == "composer_newline":
        editor = composer_editor(state)
        editor.insert("\n")
        _sync_composer(state, editor)
        state["composer_confirm"] = False
        return action
    if kind == "composer_line":
        editor = composer_editor(state)
        op = str(action.get("op") or "")
        if op == "delete":
            editor.delete()
        elif op == "home":
            editor.cursor = 0
        elif op == "end":
            editor.cursor = len(editor.text)
        elif op == "cursor_left":
            editor.cursor = max(0, editor.cursor - 1)
        elif op == "cursor_right":
            editor.cursor = min(len(editor.text), editor.cursor + 1)
        elif op == "kill_prev_word":
            editor.kill_previous_word()
        elif op == "kill_next_word":
            editor.kill_next_word()
        elif op == "kill_end":
            editor.kill_to_end()
        elif op == "kill_start":
            editor.kill_to_start()
        elif op == "yank":
            editor.yank()
        elif op == "undo":
            editor.undo()
        elif op == "redo":
            editor.redo()
        elif op == "word_left":
            editor.cursor = editor._word_left(editor.cursor)
        elif op == "word_right":
            editor.cursor = editor._word_right(editor.cursor)
        _sync_composer(state, editor)
        state["composer_confirm"] = False
        return _action("ignore")
    if kind == "composer_history":
        editor = composer_editor(state)
        delta = int(action.get("delta") or 0)
        if delta < 0:
            editor.history_up()
        else:
            editor.history_down()
        _sync_composer(state, editor)
        state["composer_confirm"] = False
        return _action("ignore")
    if kind == "composer_paste":
        editor = composer_editor(state)
        editor.insert_paste(str(action.get("text") or ""))
        _sync_composer(state, editor)
        state["composer_confirm"] = False
        return _action("ignore")
    if kind == "composer_expand_paste":
        state["composer_tokens_expanded"] = not bool(
            state.get("composer_tokens_expanded"))
        return _action("ignore")
    if kind == "composer_focus":
        state["composer_focus"] = str(action.get("focus") or "task")
        return action
    if kind == "composer_mode":
        payload = data.get("modes")
        modes = payload.get("modes") if isinstance(payload, Mapping) else None
        if isinstance(modes, Mapping):
            names = list(modes)
        elif isinstance(modes, list):
            names = [str(row.get("id") or row) if isinstance(row, Mapping) else str(row)
                     for row in modes]
        else:
            names = []
        if not names:
            state["message"] = "mode unavailable: /api/v3/modes reported no modes"
            return _action("ignore")
        current = str(state.get("composer_mode") or "")
        index = names.index(current) if current in names else 0
        state["composer_mode"] = names[(index + int(action.get("delta") or 0)) % len(names)]
        state["composer_confirm"] = False
        return action
    if kind == "composer_topology":
        current = str(state.get("composer_topology") or "")
        index = TOPOLOGY_CHOICES.index(current) if current in TOPOLOGY_CHOICES else 0
        state["composer_topology"] = TOPOLOGY_CHOICES[
            (index + int(action.get("delta") or 0)) % len(TOPOLOGY_CHOICES)]
        state["composer_confirm"] = False
        return action
    if kind == "composer_move":
        return action
    if kind == "provider":
        return action
    if kind == "provider_move":
        records = ((data.get("providers") or {}).get("providers")
                   if isinstance(data.get("providers"), Mapping) else None)
        count = len(records) if isinstance(records, list) else 0
        state["provider_selection"] = max(
            0, min(int(state.get("provider_selection") or 0) + int(action.get("delta") or 0),
                   max(0, count - 1)))
        return _action("ignore")
    if kind == "stop_request":
        selected = int(action.get("surface") if action.get("surface") is not None
                       else state.get("selected") or 0)
        state["confirm"] = ""
        state["confirm_task_id"] = ""
        if selected not in (0, 1, 4):
            state["message"] = "Stop is only available from Overview, Work or Runs."
            return _action("ignore")
        task_id = str(action.get("task_id") or state.get("selected_run_id") or "")
        status = str(action.get("selected_run_status")
                     or state.get("selected_run_status") or "")
        if not task_id:
            state["message"] = "No run is selected to stop."
            return _action("ignore")
        if permission_mode(state) == "read_only":
            state["message"] = ("denied: permission mode read_only; writes disabled")
            return _action("ignore")
        facts = status_facts(status, data.get("contract"))
        if not facts.get("cancellable"):
            state["message"] = ("conflict: run %s is %s; only a queued or running "
                                "run can be stopped" % (task_id, facts["state"]))
            return _action("ignore")
        state["confirm"] = "stop"
        state["confirm_task_id"] = task_id
        return _action("ignore")
    if kind in ("stop_confirmed", "stop_cancelled"):
        task_id = str(state.get("confirm_task_id") or "")
        state["confirm"] = ""
        state["confirm_task_id"] = ""
        if kind == "stop_cancelled":
            state["message"] = "Stop cancelled; nothing was written."
            return _action("ignore")
        return _action("stop_execute", task_id=task_id)
    if kind in ("source_add_link", "source_upload_file", "advisory_review",
                "local_engine_use", "session_replay", "session_fork",
                "session_rewind", "session_clear", "copy_selected"):
        return action
    return action
