"""Python snippet runner (Part 33, Part 123).

Runs a snippet in a fresh subprocess with a timeout and no inherited secrets.
Output is captured; a snippet that prints nothing and exits zero is `passed`,
and its value is whatever the snippet wrote to stdout — not an interpreter
namespace the caller never saw.
"""
from __future__ import annotations

import os
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

DEFAULT_TIMEOUT = 15
FORBIDDEN = ("os.system", "subprocess.Popen", "shutil.rmtree")


@dataclass
class SnippetReport:
    ok: bool
    stdout: str
    stderr: str
    exit_code: int
    seconds: float
    timed_out: bool = False

    def as_dict(self) -> Dict[str, Any]:
        return {"ok": self.ok, "stdout": self.stdout, "stderr": self.stderr,
                "exit_code": self.exit_code, "seconds": round(self.seconds, 4),
                "timed_out": self.timed_out}


def _safe_env() -> Dict[str, str]:
    out = {"PYTHONIOENCODING": "utf-8", "PYTHONHASHSEED": "0"}
    for key in ("PATH", "HOME", "TMPDIR"):
        if key in os.environ:
            out[key] = os.environ[key]
    return out


def run(code: str, *, timeout: float = DEFAULT_TIMEOUT,
        allow_forbidden: bool = False) -> SnippetReport:
    if not str(code).strip():
        raise ValueError("code is required")
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    if not allow_forbidden:
        lowered = code.lower()
        for token in FORBIDDEN:
            if token in lowered:
                return SnippetReport(False, "", "forbidden call: %s" % token, 2, 0.0)
    import subprocess
    import time
    with tempfile.TemporaryDirectory(prefix="pf-snippet-") as folder:
        script = Path(folder) / "snippet.py"
        script.write_text(str(code), encoding="utf-8")
        started = time.monotonic()
        try:
            proc = subprocess.run([sys.executable, "-I", "-S", str(script)],
                                  capture_output=True, text=True, timeout=timeout,
                                  env=_safe_env(), cwd=folder)
        except subprocess.TimeoutExpired as exc:
            out = exc.stdout or ""
            err = exc.stderr or ""
            if isinstance(out, bytes):
                out = out.decode("utf-8", "replace")
            if isinstance(err, bytes):
                err = err.decode("utf-8", "replace")
            return SnippetReport(False, out, err, -1,
                                 time.monotonic() - started, True)
        return SnippetReport(proc.returncode == 0, proc.stdout or "",
                             proc.stderr or "", proc.returncode,
                             time.monotonic() - started)
