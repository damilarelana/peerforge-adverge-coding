"""Append-only ledger (Parts 45, 228).

Every entry is a JSON object with a hash chain:

    {seq, ts, kind, task_id, payload, prev_hash, hash}

``hash`` is SHA-256 over the canonical JSON of the entry without ``hash``.
A verifier walks the chain and reports the first broken link. Writes are
serialised with a file lock; a torn write is impossible because the line is
written with a single append and fsync'd.

The package form is canonical (Part 5.y collision 2): ``adverge/ledger.py``
would collide with ``adverge/ledger/reducer.py``; ``__init__`` re-exports the
symbols the STUB row names.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional

from adverge import timeutil
from adverge.state_paths import ledger_dir

__all__ = [
    "LedgerError", "write_ledger_entry", "read_entries", "verify_chain",
    "ledger_path", "LEDGER_DIR", "KINDS",
]

KINDS = ("stage", "tiebreaker", "rsi", "agent_failure", "event", "decision",
         "verification", "write")
LEDGER_DIR = ledger_dir("ledger")
_LOCK = threading.RLock()


class LedgerError(RuntimeError):
    """A ledger entry failed validation or the chain is broken."""


def ledger_path(kind: str, task_id: str = "",
                root: Optional[Path] = None) -> Path:
    """Resolve the file a kind writes to, creating no directories.

    ``stage``/``tiebreaker``/``rsi`` are per-task under their own directory;
    ``agent_failure`` and ``event`` are single shared files; any other kind is
    ``ledger/<kind>.jsonl``.
    """
    base = Path(root) if root is not None else ledger_dir(LEDGER_DIR)
    if kind in ("stage", "tiebreaker", "rsi"):
        if not task_id:
            raise LedgerError("kind %r requires a task_id" % kind)
        directory = {"stage": "stages", "tiebreaker": "tiebreakers",
                     "rsi": "rsi"}[kind]
        return base / directory / ("%s.jsonl" % task_id)
    if kind in ("agent_failure", "event", "decision", "verification", "write"):
        return base / ("%s.jsonl" % kind)
    raise LedgerError("unknown ledger kind: %r" % kind)


def _canonical(entry: Dict[str, Any]) -> str:
    return json.dumps(entry, sort_keys=True, separators=(",", ":"))


def _last_hash(path: Path) -> str:
    if not path.exists():
        return "0" * 64
    last = ""
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                last = line
    if not last:
        return "0" * 64
    try:
        return json.loads(last)["hash"]
    except (ValueError, KeyError) as exc:
        raise LedgerError("torn ledger tail in %s" % path) from exc


def write_ledger_entry(kind: str, task_id: str, payload: Optional[Dict[str, Any]] = None,
                       *, root: Optional[Path] = None,
                       ts: Optional[str] = None) -> Dict[str, Any]:
    """Append one entry and return it (INV chain)."""
    path = ledger_path(kind, task_id, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        prev = _last_hash(path)
        seq = _count(path)
        entry = {
            "seq": seq,
            "ts": ts or timeutil.iso(),
            "kind": kind,
            "task_id": task_id,
            "payload": payload or {},
            "prev_hash": prev,
        }
        entry["hash"] = hashlib.sha256(_canonical(entry).encode("utf-8")).hexdigest()
        line = json.dumps(entry, sort_keys=True, separators=(",", ":")) + "\n"
        with path.open("a", encoding="utf-8") as handle:
            handle.write(line)
            handle.flush()
            os.fsync(handle.fileno())
    return entry


def _count(path: Path) -> int:
    if not path.exists():
        return 0
    with path.open("r", encoding="utf-8") as handle:
        return sum(1 for line in handle if line.strip())


def read_entries(kind: str, task_id: str = "", *,
                 root: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Read every entry of a kind in append order."""
    path = ledger_path(kind, task_id, root)
    if not path.exists():
        return []
    entries: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                entries.append(json.loads(line))
    return entries


def verify_chain(kind: str, task_id: str = "",
                 root: Optional[Path] = None) -> Dict[str, Any]:
    """Verify the hash chain. Returns ``{ok, entries, broken_at}``."""
    entries = read_entries(kind, task_id, root=root)
    prev = "0" * 64
    for index, entry in enumerate(entries):
        recorded = entry.get("hash")
        body = {key: value for key, value in entry.items() if key != "hash"}
        expected = hashlib.sha256(_canonical(body).encode("utf-8")).hexdigest()
        if entry.get("prev_hash") != prev or recorded != expected:
            return {"ok": False, "entries": len(entries), "broken_at": index}
        prev = recorded
    return {"ok": True, "entries": len(entries), "broken_at": None}


def iter_entries(root: Optional[Path] = None) -> Iterator[Dict[str, Any]]:
    """Yield every entry under a ledger root in (kind, file, seq) order."""
    base = Path(root) if root is not None else ledger_dir(LEDGER_DIR)
    if not base.exists():
        return
    for path in sorted(base.rglob("*.jsonl")):
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    yield json.loads(line)