"""CPU microarchitectural probe for retrieval hot paths (Part 361).

Measures store-forwarding failures per million calls with `perf stat`. Network
I/O is out of scope. When the measurement is unavailable the probe returns a
named `skipped` reason; it never writes a fabricated zero.

Stdlib only. No placeholders.
"""
from __future__ import annotations

import platform
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional

_SCOPE_ROOT = Path(__file__).resolve().parent


def _perf_available() -> bool:
    try:
        subprocess.run(["perf", "--version"], capture_output=True,
                       check=True, timeout=10)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def _events_for_platform() -> List[str]:
    machine = platform.machine().lower()
    if machine in ("x86_64", "amd64"):
        return ["ld_blocks.store_forward"]
    if machine in ("aarch64", "arm64"):
        return ["ld_blocks_partial"]
    return []


def _module_name(path: Path) -> str:
    parts = list(path.with_suffix("").parts)
    if "adverge" in parts:
        return ".".join(parts[parts.index("adverge"):])
    return path.stem


def measure_hot_path(module_path: Path | str, n_calls: int = 1_000_000,
                     runner: Optional[Callable[[List[str]], object]] = None) -> Dict:
    """Run one hot-path benchmark under `perf stat`.

    `runner` is an injection seam for tests: it receives the argv and returns an
    object with `stderr`/`returncode` (a `subprocess.CompletedProcess` shape).
    """
    path = Path(module_path)
    machine = platform.machine()
    if runner is None and not _perf_available():
        return {"skipped": "perf_not_available", "platform": machine}
    events = _events_for_platform()
    if not events:
        return {"skipped": "no_platform_event", "platform": machine}
    if int(n_calls) < 100_000:
        return {"skipped": "too_few_calls", "platform": machine}
    try:
        resolved = path.resolve()
        resolved.relative_to(_SCOPE_ROOT)
    except (OSError, ValueError):
        return {"skipped": "outside_scope", "platform": machine}

    cmd = [
        "perf", "stat", "-e", ",".join(events),
        sys.executable, "-m", _module_name(resolved),
        "--bench", "--calls", str(int(n_calls)),
    ]
    try:
        if runner is not None:
            proc = runner(cmd)
        else:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return {"skipped": "timeout", "platform": machine}
    except Exception as exc:
        return {"failures": None,
                "skipped": "invoke_failed:%s" % type(exc).__name__,
                "platform": machine}

    stderr = getattr(proc, "stderr", "") or ""
    if isinstance(stderr, bytes):
        stderr = stderr.decode("utf-8", "replace")
    failures = 0
    for event in events:
        match = re.search(r"([\d,]+)\s+%s" % re.escape(event), stderr)
        if not match:
            return {"failures": None, "skipped": "parse_failed",
                    "platform": machine}
        failures += int(match.group(1).replace(",", ""))
    return {
        "failures_per_million_calls": failures / (int(n_calls) / 1_000_000),
        "events": events,
        "platform": machine,
        "platform_relative": True,
    }


__all__ = ["measure_hot_path"]
