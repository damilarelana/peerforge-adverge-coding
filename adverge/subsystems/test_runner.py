"""Pytest runner (VER-5, Part 3.7).

Deterministic: fixed argv, no plugins beyond the project's, timeout enforced,
environment scrubbed of variables that change collection order.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

DEFAULT_TIMEOUT = 120


def run_pytest(workdir: Path, *, timeout: int = DEFAULT_TIMEOUT,
               args: List[str] | None = None) -> Dict[str, Any]:
    """Run the suite in ``workdir``. Returns exit code, output, timed_out."""
    workdir = Path(workdir)
    if not (workdir / "tests").exists():
        return {"exit": 5, "output": "no tests directory", "timed_out": False,
                "command": []}
    argv = [sys.executable, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"]
    argv += list(args or [])
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        proc = subprocess.run(argv, cwd=str(workdir), capture_output=True,
                              text=True, timeout=timeout, env=env)
        return {
            "exit": proc.returncode,
            "output": (proc.stdout + proc.stderr)[-4000:],
            "timed_out": False,
            "command": argv,
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "exit": 124,
            "output": "pytest timed out after %ss: %s" % (timeout, exc),
            "timed_out": True,
            "command": argv,
        }
    except OSError as exc:
        return {"exit": 127, "output": str(exc), "timed_out": False,
                "command": argv}