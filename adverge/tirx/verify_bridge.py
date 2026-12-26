"""TIRX verification bridge (Part 251).

Runs a verification command through the runtime harness and maps the outcome to
a verdict: pass, fail, or error. A timeout is an error, never a pass.
"""
from __future__ import annotations

from typing import Any, Dict, Sequence

from adverge.subsystems.runtime_harness import run


def verify(command: Sequence[str], *, timeout: float = 60.0) -> Dict[str, Any]:
    if not command:
        raise ValueError("command is required")
    report = run(list(command), timeout=timeout)
    if report.timed_out:
        verdict = "error"
    elif report.missing:
        verdict = "error"
    elif report.ok:
        verdict = "pass"
    else:
        verdict = "fail"
    return {"verdict": verdict, "exit_code": report.exit_code,
            "timed_out": report.timed_out, "missing": report.missing,
            "stdout": report.stdout[-2000:], "stderr": report.stderr[-2000:]}
