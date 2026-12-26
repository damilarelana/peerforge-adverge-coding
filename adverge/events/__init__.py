"""Event stream — one JSONL file per task, append-only (GRAPH-6, Part 13).

The service tails this file for SSE. Events are small, typed, and ordered by a
monotonic per-process sequence; a reader must tolerate a duplicate delivery
after reconnect (the SSE layer tags a stream-local ``seq``).
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

_LOCK = threading.Lock()
_COUNTER = 0


def emit(task_dir: Path | str, event_type: str, **payload: Any) -> Dict[str, Any]:
    """Append one event; never raises into the caller (telemetry is best-effort)."""
    global _COUNTER
    from adverge import timeutil

    with _LOCK:
        _COUNTER += 1
        seq = _COUNTER
    record: Dict[str, Any] = {"seq": seq, "ts": timeutil.iso(),
                              "type": event_type, **payload}
    path = Path(task_dir) / "events.jsonl"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
    except OSError:
        pass
    return record


def emit_event(event_type: str, payload: Optional[Mapping[str, Any]] = None, *,
               task_dir: Path | str) -> Dict[str, Any]:
    """The Part 144 spelling of `emit`, with the scope **required**.

    Part 144 writes `emit_event("routing_update", {...})` and does not name a task
    directory. A stream without a scope has nowhere to land, and the only ways to
    invent one — a module-level default, an environment guess — are how telemetry ends
    up in another task's log. So this spelling takes the payload as a mapping and
    refuses to guess the directory: `task_dir` is keyword-only and has no default.

    The two spellings share one implementation and one file format; `emit` remains the
    primary name inside this tree, and this exists so a Part-144 caller written as the
    specification says it is can keep that shape.
    """
    return emit(task_dir, str(event_type), **dict(payload or {}))


def read_events(task_dir: Path | str, *, limit: Optional[int] = None) -> list[Dict[str, Any]]:
    path = Path(task_dir) / "events.jsonl"
    if not path.exists():
        return []
    events = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                try:
                    events.append(json.loads(line))
                except ValueError:
                    continue
    return events[-limit:] if limit else events