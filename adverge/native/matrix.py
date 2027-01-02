#!/usr/bin/env python3
# adverge/native/matrix.py — PART 366 §366.2
"""Discovery binding: run `pf-matrix` and return what it found, or None.

The binary takes one JSON request on stdin and writes `{results, wall_ms,
deadline_s}` on stdout. It is a *subprocess* with a deadline, never an in-process
load: a discovery walk that hangs must be killable.

Every anomaly — binary absent, non-zero exit, unreadable JSON, a result that
carries an error, an empty model list — returns None, so `discover_models` falls
back to its own walk and the caller sees exactly the behaviour it had before.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional


def _binary() -> Optional[Path]:
    for candidate in (Path("native/dist/pf-matrix"),
                      Path(__file__).resolve().parents[2] / "native/dist/pf-matrix"):
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate
    return None


def enabled() -> bool:
    if os.environ.get("PEERFORGE_NATIVE", "").strip().lower() in {"0", "false", "no", "off"}:
        return False
    return _binary() is not None


def discover(
    base_url: str,
    protocol: str,
    api_key: str = "",
    api_key_env: str = "",
    *,
    timeout_s: int = 15,
) -> Optional[Dict[str, Any]]:
    """`{"models": [...], "pages": n}` for one provider, or None.

    A ResultRow carries `models`, `pages` and an optional `error`; there is no
    `state` field, and only a row with models and no error is usable here."""
    binary = _binary()
    if binary is None:
        return None
    request = {
        "providers": [{
            "id": "native-probe",
            "base_url": base_url,
            "protocol": protocol,
            "api_key_env": api_key_env,
        }],
        "timeout_s": int(timeout_s),
    }
    env = dict(os.environ)
    if api_key and api_key_env:
        env[api_key_env] = api_key
    try:
        done = subprocess.run(
            [str(binary)],
            input=json.dumps(request).encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout_s + 5,
            env=env,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    try:
        payload = json.loads(done.stdout.decode("utf-8", "replace") or "{}")
    except ValueError:
        return None
    results = payload.get("results") or []
    if len(results) != 1:
        return None
    row = results[0]
    if row.get("error"):
        return None
    models = row.get("models") or []
    if not models:
        return None
    pages = row.get("pages")
    return {"models": [dict(model) for model in models], "pages": int(pages or 1)}
