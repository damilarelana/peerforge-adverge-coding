"""Clean-session runner (Part 33).

Runs work in a fresh temporary directory and reports what the run left behind.
The directory is removed even when the run raises; the report says whether the
workspace was clean, so "clean session" is measured rather than asserted.
"""
from __future__ import annotations

import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional


class CleanSession:
    """A throwaway workspace with an explicit cleanup report."""

    def __init__(self, parent: Path | str | None = None):
        self.parent = Path(parent) if parent else None
        self.path: Optional[Path] = None
        self.leftovers: List[str] = []
        self.cleaned = False

    def __enter__(self) -> "CleanSession":
        self.path = Path(tempfile.mkdtemp(prefix="peerforge-session-",
                                          dir=str(self.parent) if self.parent else None))
        return self

    def __exit__(self, *exc: Any) -> None:
        self.cleanup()

    def cleanup(self) -> Dict[str, Any]:
        if self.path is None:
            return {"cleaned": False, "reason": "never entered"}
        if self.path.exists():
            self.leftovers = sorted(child.name for child in self.path.iterdir())
            shutil.rmtree(self.path, ignore_errors=False)
        self.cleaned = True
        return {"cleaned": True, "leftovers": list(self.leftovers),
                "was_clean": not self.leftovers}


@contextmanager
def session(parent: Path | str | None = None) -> Iterator[CleanSession]:
    runner = CleanSession(parent)
    with runner:
        yield runner


def run(function: Callable[[Path], Any], *,
        parent: Path | str | None = None) -> Dict[str, Any]:
    """Run ``function(workspace)`` and report its result plus cleanup."""
    result: Dict[str, Any] = {"ok": False, "error": "", "value": None}
    with CleanSession(parent) as ctx:
        try:
            result["value"] = function(ctx.path)
            result["ok"] = True
        except Exception as exc:
            result["error"] = "%s: %s" % (type(exc).__name__, exc)
        report = ctx.cleanup()
    result["cleanup"] = report
    return result
