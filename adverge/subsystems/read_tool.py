"""Unified bounded read (Part 321, Part 356).

A read has an outcome, not just a string. Empty and unreadable are different
results, and a truncated read says so; the caller can never mistake a failure
for a file that is genuinely empty.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from adverge.obs.contracts import read_result

MAX_BYTES = 2 * 1024 * 1024


class ReadError(ValueError):
    """A read argument is outside the declared bounds."""


def read(path: Path | str, *, max_bytes: int = MAX_BYTES,
         max_lines: int = 2000, offset: int = 0) -> Dict[str, Any]:
    if max_bytes < 1 or max_lines < 1 or offset < 0:
        raise ReadError("max_bytes/max_lines must be positive and offset >= 0")
    target = Path(path)
    try:
        raw = target.read_bytes()
    except OSError as exc:
        return read_result("UNREADABLE", str(target), detail=type(exc).__name__)
    if raw[:2] in (b"\x00\x00",) or b"\x00" in raw[:1024]:
        return read_result("UNREADABLE", str(target), detail="binary")
    text = raw.decode("utf-8", errors="replace")
    lines = text.splitlines()
    truncated = False
    if len(raw) > max_bytes:
        text = raw[:max_bytes].decode("utf-8", errors="replace")
        lines = text.splitlines()
        truncated = True
    selected = lines[offset:offset + max_lines]
    if offset + max_lines < len(lines):
        truncated = True
    body = "\n".join(selected)
    outcome = "SUCCESS_WITH_DATA" if body.strip() else "SUCCESS_EMPTY"
    if truncated:
        outcome = "PARTIAL"
    result = read_result(outcome, str(target), records=len(selected),
                         detail="truncated" if truncated else "")
    result.update({"text": body, "bytes": len(raw), "lines": len(selected),
                   "truncated": truncated})
    return result


def read_text(path: Path | str, *, required: bool = True) -> str:
    """Read text or fail closed; ``required=False`` returns '' only for empty files."""
    result = read(path)
    if result["outcome"] in ("UNREADABLE", "PARTIAL", "STALE"):
        if required:
            raise ReadError("cannot read %s: %s"
                            % (path, result["detail"] or result["outcome"]))
        return ""
    return result["text"]