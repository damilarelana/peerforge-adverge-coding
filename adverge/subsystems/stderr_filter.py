"""Subprocess stderr filter (Part 5.A).

Tool stderr is mostly noise with a few load-bearing lines. The filter keeps
failure evidence and drops progress chatter, so a verdict is not influenced by
a carriage-return progress bar or a deprecation notice that appears on success.

It never returns an empty string for a run that failed: if every line looked
like noise but the process exited non-zero, the last line is kept and marked.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List

NOISE_PATTERNS = (
    re.compile(r"^\s*\d+%\|"),                 # progress bars
    re.compile(r"^\s*\[notice\]"),             # pip notices
    re.compile(r"^\s*Downloading "),
    re.compile(r"^\s*Collecting "),
    re.compile(r"^\s*Requirement already satisfied"),
    re.compile(r"^\s*Cloning into "),
    re.compile(r"^\s*remote: "),
    re.compile(r"^\s*Receiving objects:"),
    re.compile(r"^\s*Resolving deltas:"),
    re.compile(r"^\s*$"),
)
DEPRECATION = re.compile(r"deprecat", re.IGNORECASE)
FAILURE = re.compile(
    r"(error|failed|failure|traceback|exception|fatal|refused|denied|"
    r"cannot|could not|not found|timed out)", re.IGNORECASE)


def classify(line: str) -> str:
    if FAILURE.search(line):
        return "failure"
    if DEPRECATION.search(line):
        return "warning"
    if any(pattern.search(line) for pattern in NOISE_PATTERNS):
        return "noise"
    return "info"


def filter_stderr(text: str, *, exit_code: int = 0,
                  keep_warnings: bool = False) -> Dict[str, Any]:
    lines = [line.rstrip("\r") for line in (text or "").splitlines()]
    kept: List[str] = []
    dropped: List[str] = []
    kinds: Dict[str, int] = {"failure": 0, "warning": 0, "info": 0, "noise": 0}
    for line in lines:
        kind = classify(line)
        kinds[kind] += 1
        if kind == "failure" or kind == "info" or (kind == "warning" and keep_warnings):
            kept.append(line)
        else:
            dropped.append(line)
    if exit_code != 0 and not any(classify(line) == "failure" for line in kept):
        marker = "[stderr-filter] exit %d with no failure line; last line kept" % exit_code
        if lines:
            kept.append(marker)
            kept.append(lines[-1])
        else:
            kept.append(marker)
    return {"text": "\n".join(kept),
            "kept": len(kept), "dropped": len(dropped),
            "kinds": kinds, "exit_code": exit_code}


def looks_like_failure(text: str) -> bool:
    return any(classify(line) == "failure" for line in (text or "").splitlines())


def join(lines: Iterable[str], *, limit: int = 200) -> str:
    rows = [str(line) for line in lines][:max(1, int(limit))]
    return "\n".join(rows)
