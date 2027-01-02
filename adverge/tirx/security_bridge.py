"""TIRX security bridge (Part 251).

Refuses a tool call whose arguments contain a secret-shaped key or an absolute
path outside the workspace, before the tool runs.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Mapping

SECRET_KEYS = ("api_key", "secret", "password", "token")


def check(args: Mapping[str, Any], *, workspace: str) -> Dict[str, Any]:
    problems = []
    for key, value in args.items():
        if any(secret in str(key).lower() for secret in SECRET_KEYS):
            problems.append("secret-shaped argument: %s" % key)
        if str(key) in ("path", "cwd") and str(value).startswith("/"):
            root = Path(workspace).resolve()
            try:
                target = Path(str(value)).resolve()
            except OSError:
                problems.append("unresolvable path: %s" % value)
                continue
            if root not in target.parents and target != root:
                problems.append("path escapes workspace: %s" % value)
    return {"ok": not problems, "problems": problems}
