"""Idempotent post-tool output hooks (Part 331).

Tool output is compacted at the boundary, once. Every hook is idempotent:
applying the same hook twice yields the same text, so a retried tool call does
not keep shrinking its own output.
"""
from __future__ import annotations

import re
from typing import Any, Callable, Dict, Iterable, List

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def strip_ansi(text: str) -> str:
    return ANSI.sub("", text)


def dedupe_lines(text: str) -> str:
    seen = set()
    out = []
    for line in text.splitlines():
        if line in seen:
            continue
        seen.add(line)
        out.append(line)
    return "\n".join(out)


def truncate(max_chars: int) -> Callable[[str], str]:
    if max_chars < 1:
        raise ValueError("max_chars must be >= 1")

    def hook(text: str) -> str:
        if len(text) <= max_chars:
            return text
        marker = "\n... [truncated %d chars]" % (len(text) - max_chars)
        return text[:max_chars] + marker
    return hook


def strip_extra_blank_lines(text: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", text)


HOOKS: Dict[str, Callable[[str], str]] = {
    "strip_ansi": strip_ansi,
    "dedupe_lines": dedupe_lines,
    "collapse_blank_lines": strip_extra_blank_lines,
}


def register(name: str, hook: Callable[[str], str]) -> None:
    if name in HOOKS:
        raise ValueError("hook already registered: %s" % name)
    HOOKS[name] = hook


def apply(text: str, names: Iterable[str], *,
          max_chars: int = 20000) -> Dict[str, Any]:
    output = text
    applied: List[str] = []
    for name in names:
        hook = HOOKS.get(name)
        if hook is None:
            continue
        output = hook(output)
        applied.append(name)
    if len(output) > max_chars:
        output = truncate(max_chars)(output)
        applied.append("truncate")
    return {"text": output, "applied": applied, "chars": len(output),
            "removed": len(text) - len(output) if len(output) <= len(text) else 0}