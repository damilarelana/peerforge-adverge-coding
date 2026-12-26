"""MCP stdio server (Part 213).

Eleven pure-query tools over JSON-RPC 2.0. The server writes protocol frames to
stdout and nothing else; diagnostics go to stderr. It never writes to the
repository and never opens a socket.
"""
from __future__ import annotations

import json
import sys
from typing import Any, Dict, Iterable, Optional, TextIO

from adverge.mcp.tools import ToolRegistry

PROTOCOL_VERSION = "2026-11-01"
SERVER_INFO = {"name": "peerforge-adverge", "version": "9.10"}


class Server:
    def __init__(self, registry: ToolRegistry):
        self.registry = registry

    def handle(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        request_id = payload.get("id")
        method = payload.get("method")
        params = payload.get("params") or {}
        if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0":
            return self._error(request_id, -32600, "invalid request")
        if not isinstance(method, str):
            return self._error(request_id, -32600, "invalid request")
        if method == "initialize":
            return self._result(request_id, {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO})
        if method == "ping":
            return self._result(request_id, {})
        if method == "tools/list":
            return self._result(request_id, {"tools": self.registry.list_tools()})
        if method == "tools/call":
            name = params.get("name") if isinstance(params, dict) else None
            if not isinstance(name, str):
                return self._error(request_id, -32602, "tools/call requires a name")
            arguments = params.get("arguments") or {}
            outcome = self.registry.call(name, arguments)
            if not outcome["ok"]:
                return self._result(request_id, {
                    "content": [{"type": "text", "text": str(outcome["error"])}],
                    "isError": True})
            return self._result(request_id, {
                "content": [{"type": "text",
                             "text": json.dumps(outcome["result"], sort_keys=True)}],
                "isError": False})
        return self._error(request_id, -32601, "method not found: %s" % method)

    @staticmethod
    def _result(request_id: Any, result: Any) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    @staticmethod
    def _error(request_id: Any, code: int, message: str) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": request_id,
                "error": {"code": code, "message": message}}


def serve(registry: ToolRegistry, stdin: Optional[TextIO] = None,
          stdout: Optional[TextIO] = None) -> int:
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    server = Server(registry)
    for line in stdin:
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except ValueError:
            response = {"jsonrpc": "2.0", "id": None,
                        "error": {"code": -32700, "message": "parse error"}}
        else:
            response = server.handle(payload)
        stdout.write(json.dumps(response, sort_keys=True) + "\n")
        stdout.flush()
    return 0


def main(argv: Optional[Iterable[str]] = None) -> int:
    # Keys live outside the checkout; load them once before serving tools.
    from adverge.security import secrets_store
    secrets_store.load_env_file()
    from adverge.mcp.structural_tools import default_registry

    return serve(default_registry())