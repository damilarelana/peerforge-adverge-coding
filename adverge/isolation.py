#!/usr/bin/env python3
"""adverge/isolation.py — fail-closed workspace containment (Part 5.C.2 / P0-5).

Authority: §233.2.2 (v9.9 S-03 FIX). This module is the single filesystem
containment primitive referenced by Part 3.8 (IB-1..IB-5). It is deliberately
dependency-free: import-safe, callable, and impossible to pass without doing
the work.
"""
import os
import pathlib
import stat
from typing import List, Optional

__all__ = ["enforce_workspace_permissions"]


def enforce_workspace_permissions(
        path: pathlib.Path,
        mode: int = 0o700,
        allowed_roots: Optional[List[pathlib.Path]] = None) -> pathlib.Path:
    """Create ``path`` with ``mode`` and prove it cannot escape ``allowed_roots``.

    Fail-closed behaviour:
      * the path is resolved before any check, so a symlinked component cannot
        smuggle a write outside the allowed roots after validation;
      * when ``allowed_roots`` is supplied, an escaping path raises ValueError;
      * the directory is created with ``mode``, then the mode is re-read and
        verified, so a permissive umask or a pre-existing directory cannot
        silently leave the workspace group/world accessible.

    Callers that materialise an untrusted agent-controlled path MUST pass
    ``allowed_roots`` (Part 3.8 IB-1..5); omitting it enforces the mode only.
    """
    resolved = pathlib.Path(path).resolve()
    roots = [pathlib.Path(r).resolve() for r in (allowed_roots or [])]
    if roots and not any(resolved == r or r in resolved.parents for r in roots):
        raise ValueError(
            "workspace %s escapes allowed roots %s"
            % (resolved, tuple(str(r) for r in roots)))
    resolved.mkdir(parents=True, exist_ok=True)
    os.chmod(resolved, mode)
    actual = stat.S_IMODE(resolved.stat().st_mode)
    if actual != mode:
        raise PermissionError(
            "workspace %s mode is %s, expected %s"
            % (resolved, oct(actual), oct(mode)))
    return resolved
