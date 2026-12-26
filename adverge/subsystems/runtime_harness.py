"""Runtime harness (Part 33, Part 131).

Runs one command with a timeout, a byte cap, and a clean environment. The report
distinguishes a timeout from a failure and from a missing command, because those
three need different actions.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

DEFAULT_TIMEOUT = 60
DEFAULT_CAP = 200_000


@dataclass
class RunReport:
    command: List[str]
    ok: bool
    exit_code: Optional[int]
    stdout: str
    stderr: str
    seconds: float
    timed_out: bool = False
    missing: bool = False
    truncated: bool = False

    def as_dict(self) -> Dict[str, Any]:
        return {"command": list(self.command), "ok": self.ok,
                "exit_code": self.exit_code, "stdout": self.stdout,
                "stderr": self.stderr, "seconds": round(self.seconds, 4),
                "timed_out": self.timed_out, "missing": self.missing,
                "truncated": self.truncated}


def _clip(text: str, cap: int) -> tuple[str, bool]:
    if len(text) <= cap:
        return text, False
    return text[:cap], True


def run(command: Sequence[str], *, cwd: Optional[str] = None,
        timeout: float = DEFAULT_TIMEOUT, cap: int = DEFAULT_CAP,
        env: Optional[Dict[str, str]] = None) -> RunReport:
    rows = [str(part) for part in command]
    if not rows:
        raise ValueError("command is empty")
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    if shutil.which(rows[0]) is None and not os.path.isabs(rows[0]):
        return RunReport(rows, False, None, "", "command not found: %s" % rows[0],
                         0.0, missing=True)
    started = time.monotonic()
    try:
        proc = subprocess.run(rows, cwd=cwd, capture_output=True, text=True,
                              timeout=timeout, env=env)
    except subprocess.TimeoutExpired as exc:
        elapsed = time.monotonic() - started
        out = exc.stdout or ""
        err = exc.stderr or ""
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        if isinstance(err, bytes):
            err = err.decode("utf-8", "replace")
        out, cut_out = _clip(out, cap)
        err, cut_err = _clip(err, cap)
        return RunReport(rows, False, None, out, err, elapsed, True, False,
                         cut_out or cut_err)
    elapsed = time.monotonic() - started
    out, cut_out = _clip(proc.stdout or "", cap)
    err, cut_err = _clip(proc.stderr or "", cap)
    return RunReport(rows, proc.returncode == 0, proc.returncode, out, err,
                     elapsed, False, False, cut_out or cut_err)
