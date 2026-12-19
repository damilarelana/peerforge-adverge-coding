"""MCP tool registry (Part 213, Part 247).

The server is pure query: a tool either reads and returns data, or it is not
registered. Registration is explicit, names are unique, and a call validates its
arguments before the handler runs.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Mapping, Optional


class ToolError(ValueError):
    """Unknown tool, invalid arguments, or a non-read-only tool."""


@dataclass
class Tool:
    name: str
    description: str
    handler: Callable[[Dict[str, Any]], Any]
    schema: Dict[str, Any] = field(default_factory=dict)
    read_only: bool = True

    def __post_init__(self) -> None:
        if not self.name or not self.name.replace("_", "").replace("-", "").isalnum():
            raise ToolError("invalid tool name: %r" % self.name)
        if not callable(self.handler):
            raise ToolError("tool %s has no handler" % self.name)
        if not self.read_only:
            raise ToolError("tool %s is not read-only; the MCP surface is pure query"
                            % self.name)


class ToolRegistry:
    def __init__(self):
        self._tools: Dict[str, Tool] = {}

    def register(self, tool: Tool) -> Tool:
        if tool.name in self._tools:
            raise ToolError("tool already registered: %s" % tool.name)
        self._tools[tool.name] = tool
        return tool

    def get(self, name: str) -> Optional[Tool]:
        return self._tools.get(name)

    def names(self) -> List[str]:
        return sorted(self._tools)

    def list_tools(self) -> List[Dict[str, Any]]:
        return [{"name": tool.name, "description": tool.description,
                 "inputSchema": tool.schema or {"type": "object",
                                                "properties": {}}}
                for _, tool in sorted(self._tools.items())]

    def call(self, name: str, arguments: Mapping[str, Any] | None = None) -> Dict[str, Any]:
        tool = self._tools.get(name)
        if tool is None:
            return {"ok": False, "error": "unknown tool: %s" % name}
        args = dict(arguments or {})
        error = self._validate(tool, args)
        if error:
            return {"ok": False, "error": error}
        try:
            return {"ok": True, "result": tool.handler(args)}
        except Exception as exc:
            return {"ok": False,
                    "error": "%s: %s" % (type(exc).__name__, exc)}

    @staticmethod
    def _validate(tool: Tool, args: Dict[str, Any]) -> str:
        schema = tool.schema or {}
        required = list(schema.get("required", []) or [])
        missing = [key for key in required if key not in args]
        if missing:
            return "missing required argument(s): %s" % ", ".join(missing)
        properties = schema.get("properties", {}) or {}
        for key in args:
            if properties and key not in properties:
                return "unknown argument: %s" % key
        return ""