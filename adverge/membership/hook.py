"""Membership hook (Part 283).

Runs an admission callback and reports its outcome. A hook that raises rejects
the candidate rather than crashing the admission flow.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Mapping


def invoke(hook: Callable[[Mapping[str, Any]], bool], candidate: Mapping[str, Any]) -> Dict[str, Any]:
    if not callable(hook):
        raise ValueError("hook must be callable")
    try:
        return {"admitted": bool(hook(candidate)), "error": ""}
    except Exception as exc:
        return {"admitted": False, "error": "%s: %s" % (type(exc).__name__, exc)}


def write_blocked(task_dir, payload):
    """Atomically write `.blocked.json`; the resume path reads it verbatim."""
    import json
    import os
    import tempfile
    from pathlib import Path

    task_dir = Path(task_dir)
    task_dir.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(task_dir), prefix=".blocked-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(dict(payload), handle, indent=2, sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
        target = task_dir / ".blocked.json"
        os.replace(tmp, target)
        return target
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def read_blocked(task_dir):
    """Read the hold record, or None when the run is not held."""
    import json
    from pathlib import Path

    try:
        data = json.loads((Path(task_dir) / ".blocked.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None
