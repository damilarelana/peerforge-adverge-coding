"""Persisted TUI session journal, replay, fork, rewind and permission grants.

All writes stay under the product's existing state root
(``secrets_store.state_dir()`` — ``ADVERGE_STATE_DIR`` wins when set). Task and
run records remain the source of truth on the service; this module only records
operator-session events and UI preferences. Journal payloads are redacted and
secret-named fields are dropped before they reach disk.
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from . import primitives

SESSION_VERSION = 1
MAX_JOURNAL_EVENTS = 5000
MAX_JOURNAL_BYTES = 1_000_000
MAX_FIELD_CHARS = 4000

#: UI fields safe (and useful) to resume across sessions.
_STATE_KEYS = (
    "selected", "view", "detail", "row", "filter_text", "composer_mode",
    "composer_topology", "composer_workspace", "composer_history",
    "selected_run_id", "selected_run_status", "permission_mode",
    "permission_grants", "attention", "fullscreen", "activity_tab",
    "quality_tab", "follow", "drawer", "quality_scroll", "transcript_scroll",
)

_SECRET_KEY_RE = re.compile(
    r"(secret|password|passwd|api[_-]?key|authorization|cookie|bearer|token)",
    re.I)


def state_root() -> Path:
    """The TUI's directory under the existing user state root."""
    override = str(os.environ.get("ADVERGE_STATE_DIR") or "").strip()
    if override:
        return Path(override).expanduser() / "tui"
    try:
        from adverge.security import secrets_store
        return Path(secrets_store.state_dir()) / "tui"
    except Exception:  # pragma: no cover - fallback only on a broken import
        return Path.home() / ".config" / "peerforge" / "state" / "tui"


def sessions_root(root: Optional[os.PathLike | str] = None) -> Path:
    return Path(root) if root is not None else state_root() / "sessions"


def _new_session_id() -> str:
    return "%s-%s" % (time.strftime("%Y%m%d-%H%M%S"),
                      uuid.uuid4().hex[:8])


def _clean_string(value: str, limit: int = MAX_FIELD_CHARS) -> str:
    value = primitives.redact_preview(value)
    if limit > 0 and len(value) > limit:
        value, _trimmed, _removed = primitives.trim_preserving_edges(
            value, limit, head_ratio=0.3,
            marker="\n... [session trimmed %d chars] ...\n")
    return value


def state_fingerprint(state: Mapping[str, Any]) -> Tuple[Any, ...]:
    """Stable comparison key for the persisted subset of a live UI state."""
    return tuple(repr(sanitize_payload(state.get(key))) for key in _STATE_KEYS)


def sanitize_payload(value: Any, *, depth: int = 0) -> Any:
    """Strip secret-named keys and redact secret shapes before persistence."""
    if depth > 8:
        return None
    if isinstance(value, Mapping):
        out: Dict[str, Any] = {}
        for key, item in value.items():
            name = str(key)
            if _SECRET_KEY_RE.search(name):
                continue
            out[name] = sanitize_payload(item, depth=depth + 1)
        return out
    if isinstance(value, (list, tuple)):
        return [sanitize_payload(item, depth=depth + 1) for item in value]
    if isinstance(value, str):
        return _clean_string(value)
    if isinstance(value, (bool, int, float)) or value is None:
        return value
    return _clean_string(str(value))


class TuiSession:
    """One operator session: append-only event journal + atomic state snapshot."""

    def __init__(self, session_id: str, root: Optional[os.PathLike | str] = None) -> None:
        self.session_id = str(session_id)
        self.root = sessions_root(root)
        self.directory = self.root / self.session_id
        self.events_path = self.directory / "events.jsonl"
        self.state_path = self.directory / "state.json"
        self.journal = primitives.EventJournal(self.events_path)
        self._next_seq: Optional[int] = None
        self._next_seq = self._read_next_seq()

    # -- construction / discovery --------------------------------------
    @classmethod
    def create(cls, root: Optional[os.PathLike | str] = None,
               session_id: Optional[str] = None) -> "TuiSession":
        session = cls(session_id or _new_session_id(), root)
        session.directory.mkdir(parents=True, exist_ok=True)
        if not session.state_path.exists():
            primitives.atomic_write_json(session.state_path, {})
        return session

    @classmethod
    def list_ids(cls, root: Optional[os.PathLike | str] = None) -> List[str]:
        base = sessions_root(root)
        try:
            entries = []
            for child in base.iterdir():
                if not child.is_dir():
                    continue
                if (child / "events.jsonl").exists() or (child / "state.json").exists():
                    entries.append(child.name)
            return sorted(entries)
        except OSError:
            return []

    @classmethod
    def latest(cls, root: Optional[os.PathLike | str] = None) -> Optional["TuiSession"]:
        ids = cls.list_ids(root)
        if not ids:
            return None
        return cls(ids[-1], root)

    @classmethod
    def resume_or_create(cls, root: Optional[os.PathLike | str] = None
                         ) -> Tuple["TuiSession", Dict[str, Any], List[Dict[str, Any]], int]:
        session = cls.latest(root)
        if session is None:
            session = cls.create(root)
            return session, {}, [], 0
        events, damaged = session.replay()
        state = session.load_state()
        return session, state, events, damaged

    # -- journal --------------------------------------------------------
    def _read_next_seq(self) -> int:
        events, _damaged = self.replay()
        highest = -1
        for row in events:
            seq = row.get("seq")
            if isinstance(seq, int) and seq > highest:
                highest = seq
        return highest + 1

    def append(self, kind: str, **fields: Any) -> Dict[str, Any]:
        if self._next_seq is None:
            self._next_seq = self._read_next_seq()
        row: Dict[str, Any] = {"kind": str(kind or "event"),
                               "session": self.session_id,
                               "seq": int(self._next_seq)}
        cleaned = sanitize_payload(fields)
        if isinstance(cleaned, dict):
            row.update(cleaned)
        stored = self.journal.append(row)
        self._next_seq += 1
        self._enforce_bounds()
        return stored

    def _enforce_bounds(self) -> None:
        try:
            size = self.events_path.stat().st_size
        except OSError:
            return
        if size <= MAX_JOURNAL_BYTES:
            return
        events, _damaged = self.replay()
        if len(events) > MAX_JOURNAL_EVENTS:
            events = events[-MAX_JOURNAL_EVENTS:]
        self.journal.rewrite(events)

    def replay(self) -> Tuple[List[Dict[str, Any]], int]:
        return self.journal.read()

    def event_count(self) -> int:
        events, _damaged = self.replay()
        return len(events)

    # -- state snapshot -------------------------------------------------
    def load_state(self) -> Dict[str, Any]:
        try:
            payload = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return payload if isinstance(payload, dict) else {}

    def save_state(self, state: Mapping[str, Any]) -> Dict[str, Any]:
        safe: Dict[str, Any] = {"version": SESSION_VERSION,
                               "session_id": self.session_id,
                               "saved_at": time.time()}
        for key in _STATE_KEYS:
            if key in state:
                safe[key] = sanitize_payload(state[key])
        primitives.atomic_write_json(self.state_path, safe)
        return safe

    # -- lifecycle ------------------------------------------------------
    def fork(self, new_id: Optional[str] = None, root: Optional[os.PathLike | str] = None
             ) -> "TuiSession":
        target_id = str(new_id or (_new_session_id() + "-fork"))
        target = TuiSession(target_id, root if root is not None else self.root)
        target.directory.mkdir(parents=True, exist_ok=True)
        self.journal.fork_to(target.events_path)
        state = self.load_state()
        state["session_id"] = target.session_id
        state["forked_from"] = self.session_id
        state["version"] = SESSION_VERSION
        primitives.atomic_write_json(target.state_path, state)
        target._next_seq = target._read_next_seq()
        return target

    def rewind(self, *, keep: Optional[int] = None, drop_last: int = 1
               ) -> Dict[str, int]:
        """Drop the newest journal events (never touches task/run records)."""
        events, damaged = self.replay()
        before = len(events)
        if keep is None:
            keep = max(0, before - max(0, int(drop_last)))
        keep = max(0, min(int(keep), before))
        kept = events[:keep]
        self.journal.rewrite(kept)
        self._next_seq = self._read_next_seq()
        return {"before": before, "kept": len(kept),
                "removed": before - len(kept), "damaged": damaged}

    def rollover(self) -> Dict[str, Any]:
        """Archive the current journal and start a fresh empty session log."""
        events, damaged = self.replay()
        archived: Optional[Path] = None
        if self.events_path.exists():
            stamp = "%s-%d" % (time.strftime("%Y%m%d-%H%M%S"), os.getpid())
            archived = self.directory / ("events-%s.jsonl" % stamp)
            suffix = 1
            while archived.exists():
                archived = self.directory / ("events-%s-%d.jsonl" % (stamp, suffix))
                suffix += 1
            os.replace(self.events_path, archived)
        primitives.atomic_write_json(self.state_path, {
            "version": SESSION_VERSION, "session_id": self.session_id,
            "rolled_over_at": time.time()})
        self._next_seq = 0
        return {"archived": str(archived) if archived else "",
                "events": len(events), "damaged": damaged}

    def clear(self, *, archive: bool = False) -> Dict[str, Any]:
        """Empty the journal/state; optionally archive the old journal first."""
        if archive:
            return self.rollover()
        events, damaged = self.replay()
        self.journal.rewrite([])
        primitives.atomic_write_json(self.state_path, {
            "version": SESSION_VERSION, "session_id": self.session_id,
            "cleared_at": time.time()})
        self._next_seq = 0
        return {"archived": "", "events": len(events), "damaged": damaged}


# --------------------------------------------------------------- grants


def permissions_path(root: Optional[os.PathLike | str] = None) -> Path:
    base = (Path(root) if root is not None else state_root())
    return base / "permissions.json"


def load_always_grants(root: Optional[os.PathLike | str] = None) -> List[str]:
    try:
        payload = json.loads(permissions_path(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if isinstance(payload, Mapping):
        payload = payload.get("always")
    if not isinstance(payload, list):
        return []
    return [str(item) for item in payload if isinstance(item, str) and item]


def save_always_grant(action: str, root: Optional[os.PathLike | str] = None) -> List[str]:
    action = str(action or "").strip()
    current = load_always_grants(root)
    if action and action not in current:
        current.append(action)
    primitives.atomic_write_json(permissions_path(root), {"always": current})
    return current


def append_session_event(session: TuiSession, kind: str, **fields: Any) -> Dict[str, Any]:
    return session.append(kind, **fields)


def format_session_summary(session_id: str = "", events: int = 0,
                           damaged: int = 0) -> str:
    sid = session_id or "—"
    text = "session %s · events %d · damaged %d" % (sid, int(events), int(damaged))
    return text[:120]


__all__ = [
    "SESSION_VERSION", "MAX_JOURNAL_EVENTS", "MAX_JOURNAL_BYTES", "TuiSession",
    "state_root", "sessions_root", "permissions_path", "load_always_grants",
    "save_always_grant", "sanitize_payload", "append_session_event",
    "format_session_summary",
]
