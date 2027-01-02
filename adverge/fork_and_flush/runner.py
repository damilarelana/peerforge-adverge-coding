"""Fork runner (Part 325).

Runs a fork's work in isolation and reports its outcome plus the files it
changed. A fork that raises is recorded as failed with the error; it does not
abort the parent.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict

from adverge.subsystems.isolation_engine import run as isolated_run


def run(worker: Callable[[Path], Any], source: Path | str,
        workspace: Path | str) -> Dict[str, Any]:
    report = isolated_run(worker, source, workspace)
    changes = report.get("changes", {})
    return {"ok": report["ok"], "error": report["error"],
            "value": report.get("value"),
            "changed": bool(changes.get("created") or changes.get("modified")
                            or changes.get("deleted")),
            "changes": changes,
            "source_untouched": report.get("source_untouched", False)}
