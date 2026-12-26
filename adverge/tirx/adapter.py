"""TIRX adapter (Part 251).

Wraps an external tool call behind a uniform result shape. A tool error is
returned as `ok=False` with the message; it is never raised into the caller's
control flow.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Mapping


@dataclass(frozen=True)
class ToolResult:
    ok: bool
    value: Any = None
    error: str = ""
    tool: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {"ok": self.ok, "value": self.value, "error": self.error,
                "tool": self.tool}


def call(tool: str, function: Callable[..., Any], /, **kwargs: Any) -> ToolResult:
    if not str(tool).strip():
        raise ValueError("tool name is required")
    if not callable(function):
        raise ValueError("function must be callable")
    try:
        return ToolResult(True, function(**kwargs), "", tool)
    except Exception as exc:
        return ToolResult(False, None, "%s: %s" % (type(exc).__name__, exc), tool)
