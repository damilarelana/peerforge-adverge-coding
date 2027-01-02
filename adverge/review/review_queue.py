"""Review queue (Part 347).

An ordered queue of review items with a required reason for decisions. Deciding
an unknown item is refused.

The in-memory :class:`ReviewQueue` is the original contract.  The file-backed
functions below are the runtime persistence seam for
``tasks/<id>/review_queue.json``: a producer writes bounded items, a decision
carries actor/reason/timestamp/version optimistically, and the next run boundary
consumes a decision or refuses to continue while an item is still pending.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional

FILE_NAME = "review_queue.json"
MAX_ITEMS = 50
MAX_TEXT = 2000
MAX_REASON = 500
MAX_ACTOR = 80
MAX_DIFF = 8000
MAX_EVIDENCE_ITEMS = 12
ACTIONS = ("approve", "reject", "defer", "approve-with-note")
DECIDED_STATUSES = {
    "approve": "approved",
    "approve-with-note": "approved",
    "reject": "rejected",
    "defer": "deferred",
}
PENDING_STATUSES = ("", "pending", "open")
_LOCK = threading.RLock()
_SECRET = re.compile(
    r"(sk-[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_-]{20,}|ghp_[A-Za-z0-9]{20,}"
    r"|xox[baprs]-[A-Za-z0-9-]{10,}|(?i:bearer)\s+[A-Za-z0-9._-]{10,})")


class ReviewQueueError(ValueError):
    """The review queue could not be read or written honestly."""


class ReviewConflict(ReviewQueueError):
    """A decision lost an optimistic-version or state check."""


class ReviewNotFound(ReviewQueueError):
    """No item with that id exists in the task queue."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z")


def _bound_text(value: Any, cap: int = MAX_TEXT) -> str:
    text = "" if value is None else str(value)
    text = _SECRET.sub("[redacted]", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max(1, int(cap))]


def _bound_value(value: Any, *, depth: int = 0) -> Any:
    """Keep evidence JSON-serialisable and bounded; no unbounded blobs."""
    if depth > 3:
        return _bound_text(value, 200)
    if value is None or isinstance(value, (bool, int, float)):
        if isinstance(value, float):
            return value if value == value and abs(value) != float("inf") else None
        return value
    if isinstance(value, str):
        return _bound_text(value, 500)
    if isinstance(value, Mapping):
        out: Dict[str, Any] = {}
        for key in list(value)[:MAX_EVIDENCE_ITEMS]:
            out[_bound_text(key, 80) or "key"] = _bound_value(
                value.get(key), depth=depth + 1)
        return out
    if isinstance(value, (list, tuple)):
        return [_bound_value(item, depth=depth + 1)
                for item in list(value)[:MAX_EVIDENCE_ITEMS]]
    return _bound_text(value, 200)


def path_for(task_dir: Path | str) -> Path:
    return Path(task_dir) / FILE_NAME


def _atomic_write(path: Path, payload: Any) -> None:
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ReviewQueueError("review queue directory is not writable: %s" % exc) from exc
    handle = None
    tmp_name = ""
    try:
        handle = tempfile.NamedTemporaryFile(
            "w", dir=str(path.parent), prefix=path.name + ".", delete=False,
            encoding="utf-8")
        tmp_name = handle.name
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
        handle.close()
        handle = None
        os.chmod(tmp_name, 0o600)
        os.replace(tmp_name, path)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    except OSError as exc:
        raise ReviewQueueError("review queue is not writable: %s" % exc) from exc
    finally:
        if handle is not None:
            try:
                handle.close()
            except OSError:
                pass
        if tmp_name:
            try:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
            except OSError:
                pass


def load(task_dir: Path | str) -> List[Dict[str, Any]]:
    """Read one task's queue; a corrupt file is an error, not an empty list."""
    path = path_for(task_dir)
    if not path.exists():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ReviewQueueError("review queue is unreadable: %s" % exc) from exc
    except ValueError as exc:
        raise ReviewQueueError("review queue is corrupt: %s" % exc) from exc
    if not isinstance(payload, list):
        raise ReviewQueueError("review queue is corrupt: expected a list")
    if any(not isinstance(row, dict) for row in payload):
        raise ReviewQueueError("review queue is corrupt: every item must be an object")
    return [dict(row) for row in payload]


def save(task_dir: Path | str, items: Iterable[Mapping[str, Any]]) -> None:
    rows = [dict(row) for row in items][:MAX_ITEMS]
    _atomic_write(path_for(task_dir), rows)


def produce(task_dir: Path | str, *, item_id: str, reason: str,
            title: str = "", summary: str = "", agent: str = "",
            mode: str = "", task_id: Optional[str] = None,
            evidence: Optional[Any] = None,
            invariants: Optional[Iterable[Any]] = None,
            diff: str = "", requested: str = "approve or reject",
            risk: str = "review", kind: str = "review_gate") -> Dict[str, Any]:
    """Append one bounded review item to ``tasks/<id>/review_queue.json``."""
    ident = _bound_text(item_id, 120)
    why = _bound_text(reason, MAX_REASON)
    if not ident or not why:
        raise ReviewQueueError("item id and reason are required")
    root = Path(task_dir)
    with _LOCK:
        items = load(root)
        for existing in items:
            if str(existing.get("id")) == ident:
                return existing
        now = time.time()
        item = {
            "id": ident,
            "task_id": _bound_text(task_id or root.name, 120),
            "run_id": _bound_text(task_id or root.name, 120),
            "mode": _bound_text(mode, 80),
            "kind": _bound_text(kind, 60) or "review_gate",
            "reason": why,
            "title": _bound_text(title or reason, 200),
            "summary": _bound_text(summary, MAX_TEXT),
            "diff": _bound_text(diff, MAX_DIFF),
            "agent": _bound_text(agent, 80),
            "producing_agent": _bound_text(agent, 80),
            "risk": _bound_text(risk, 40),
            "requested": _bound_text(requested, 80),
            "invariants": [_bound_value(row) for row in
                           list(invariants or [])[:MAX_EVIDENCE_ITEMS]],
            "evidence": _bound_value(evidence if evidence is not None else {}),
            "created_at": _now_iso(),
            "created": now,
            "status": "pending",
            "version": 1,
            "decision": None,
            "decision_reason": "",
            "actor": None,
            "decided_at": None,
            "applied_at": None,
            "applied_version": None,
        }
        items.append(item)
        save(root, items[-MAX_ITEMS:])
        return item


def find(task_dir: Path | str, item_id: str) -> Optional[Dict[str, Any]]:
    for item in load(task_dir):
        if str(item.get("id")) == str(item_id):
            return item
    return None


def pending(task_dir: Path | str) -> List[Dict[str, Any]]:
    return [item for item in load(task_dir)
            if str(item.get("status") or "").lower() in PENDING_STATUSES]


def decide(task_dir: Path | str, item_id: str, action: str, *,
           actor: str = "operator", reason: str = "",
           expected_version: Optional[int] = None) -> Dict[str, Any]:
    """Persist one decision atomically with optimistic version control."""
    action_text = str(action or "").strip().lower()
    if action_text not in ACTIONS:
        raise ReviewQueueError("unknown review action")
    reason_text = _bound_text(reason, MAX_REASON)
    if action_text == "reject" and not reason_text:
        raise ReviewQueueError("a rejection requires a reason")
    actor_text = _bound_text(actor, MAX_ACTOR) or "operator"
    root = Path(task_dir)
    with _LOCK:
        items = load(root)
        index = next((i for i, row in enumerate(items)
                      if str(row.get("id")) == str(item_id)), None)
        if index is None:
            raise ReviewNotFound("review item not found: %s" % item_id)
        item = items[index]
        current = int(item.get("version", 1) or 1)
        status = str(item.get("status") or "pending").lower()
        if status not in PENDING_STATUSES:
            raise ReviewConflict(
                "review item %s was already decided (%s)" % (item_id, status))
        if expected_version is not None and int(expected_version) != current:
            raise ReviewConflict(
                "review item %s changed (expected version %s, current %s)"
                % (item_id, expected_version, current))
        item["status"] = DECIDED_STATUSES[action_text]
        item["decision"] = action_text
        item["decision_reason"] = reason_text
        item["actor"] = actor_text
        item["decided_at"] = _now_iso()
        item["decided_ts"] = time.time()
        item["previous_version"] = current
        item["version"] = current + 1
        items[index] = item
        save(root, items)
        return dict(item)


def apply_decisions(task_dir: Path | str) -> Dict[str, Any]:
    """Consume decided-but-unapplied items at a run boundary.

    Returns ``pending`` (still-undecided items; the boundary must refuse) and
    ``applied`` (rows whose decision was applied now).  A corrupt queue raises
    :class:`ReviewQueueError` so the caller can refuse rather than guess.
    """
    root = Path(task_dir)
    with _LOCK:
        items = load(root)
        pending_rows = [row for row in items
                        if str(row.get("status") or "pending").lower()
                        in PENDING_STATUSES]
        if pending_rows:
            # Refuse the whole boundary while any item is open; a decision is
            # consumed only on a boundary that is actually allowed to proceed.
            return {"pending": pending_rows, "applied": []}
        applied: List[Dict[str, Any]] = []
        changed = False
        for item in items:
            status = str(item.get("status") or "").lower()
            if status not in ("approved", "rejected", "deferred"):
                continue
            if item.get("applied_at"):
                continue
            item["applied_at"] = _now_iso()
            item["applied_version"] = int(item.get("version", 1) or 1)
            applied.append({
                "id": str(item.get("id") or ""),
                "status": status,
                "action": item.get("decision"),
                "reason": item.get("decision_reason") or "",
                "actor": item.get("actor") or "",
                "version": item.get("version"),
                "task_id": item.get("task_id") or root.name,
            })
            changed = True
        if changed:
            save(root, items)
        return {"pending": pending_rows, "applied": applied}


def resume_prefix(applied: Iterable[Mapping[str, Any]]) -> str:
    rows = list(applied)
    if not rows:
        return ""
    lines = ["# Review decisions applied"]
    for row in rows[:MAX_ITEMS]:
        lines.append("- %s: %s by %s (%s)" % (
            _bound_text(row.get("id"), 120),
            _bound_text(row.get("status"), 40),
            _bound_text(row.get("actor"), 80) or "operator",
            _bound_text(row.get("reason"), 200) or "no reason"))
    return "\n".join(lines) + "\n\n"


class ReviewQueue:
    def __init__(self) -> None:
        self._items: List[Dict[str, Any]] = []

    def add(self, item_id: str, *, reason: str) -> Dict[str, Any]:
        if not item_id.strip() or not reason.strip():
            raise ValueError("item id and reason are required")
        row = {"id": item_id, "reason": reason, "state": "open"}
        self._items.append(row)
        return row

    def decide(self, item_id: str, *, accept: bool, reason: str) -> Dict[str, Any]:
        if not reason.strip():
            raise ValueError("a decision needs a reason")
        for row in self._items:
            if row["id"] == item_id and row["state"] == "open":
                row["state"] = "accepted" if accept else "rejected"
                row["decision_reason"] = reason
                return row
        raise KeyError("no open item: %s" % item_id)

    def open_items(self) -> List[Dict[str, Any]]:
        return [row for row in self._items if row["state"] == "open"]
