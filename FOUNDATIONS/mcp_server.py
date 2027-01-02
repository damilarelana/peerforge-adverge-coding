#!/usr/bin/env python3
"""PeerForge Adverge — FOUNDATIONS MCP server (Part 213 §B).

Eleven pure-query tools over stdio JSON-RPC. No network listener, no
subprocess, no writes to validated paths. The server is intentionally small:
it answers questions about the specification and the on-disk manifests and
returns an explicit error when a datum is absent. It never fabricates state.

Run: python3 FOUNDATIONS/mcp_server.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOUND = ROOT / "FOUNDATIONS"
SPEC = ROOT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"
TASKS = ROOT / "tasks"

MODES = [
    "swarm_solo", "swarm_relay", "swarm_convergence", "swarm_sidekick", "swarm_verifier",
    "swarm_reviewer", "swarm_batch", "swarm_rsi", "swarm_system",
]
AGENTS = [
    "opencode", "pi", "omp", "hermes", "dsh", "prime-agent", "ante",
]

TOOLS = [
    {"name": "info", "description": "Specification path, version, and line count.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "capabilities", "description": "Capability summary from docs/CAPABILITIES.md.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "health", "description": "Read-only health of the specification tree.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "schema", "description": "FOUNDATIONS schema manifest.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "modes", "description": "The nine registered execution modes.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "agents", "description": "The canonical ten-agent pool.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "tasks", "description": "Task ids present under tasks/ (read-only listing).",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "status", "description": "Status for one task id.",
     "inputSchema": {"type": "object", "properties": {"task_id": {"type": "string"}}, "required": ["task_id"]}},
    {"name": "result", "description": "Final result for one task id.",
     "inputSchema": {"type": "object", "properties": {"task_id": {"type": "string"}}, "required": ["task_id"]}},
    {"name": "queue", "description": "Queue depth from the local task tree.",
     "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "events", "description": "Recent events for one task id.",
     "inputSchema": {"type": "object", "properties": {"task_id": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["task_id"]}},
]


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def _task_dir(task_id: str) -> Path:
    return TASKS / str(task_id)


def _safe_task_id(task_id: str) -> bool:
    value = str(task_id or "")
    return bool(value) and "/" not in value and "\\" not in value and value not in (".", "..")


def tool_info() -> dict:
    text = _read_text(SPEC)
    return {
        "spec": str(SPEC.relative_to(ROOT)),
        "exists": SPEC.is_file(),
        "version": "9.9",
        "lines": len(text.splitlines()) if text else 0,
    }


def tool_capabilities() -> dict:
    text = _read_text(ROOT / "docs" / "CAPABILITIES.md")
    return {"path": "docs/CAPABILITIES.md", "present": bool(text), "chars": len(text)}


def tool_health() -> dict:
    return {
        "status": "ok" if SPEC.is_file() and FOUND.is_dir() else "degraded",
        "spec": SPEC.is_file(),
        "foundations": FOUND.is_dir(),
        "schema": (FOUND / "schema.yaml").is_file(),
        "hash": (FOUND / "hash.txt").is_file(),
    }


def tool_schema() -> dict:
    text = _read_text(FOUND / "schema.yaml")
    return {"path": "FOUNDATIONS/schema.yaml", "present": bool(text), "content": text[:4000]}


def tool_modes() -> dict:
    return {"modes": MODES, "count": len(MODES)}


def tool_agents() -> dict:
    return {"agents": AGENTS, "count": len(AGENTS)}


def tool_tasks() -> dict:
    if not TASKS.is_dir():
        return {"tasks": [], "count": 0}
    ids = sorted(p.name for p in TASKS.iterdir() if p.is_dir())
    return {"tasks": ids, "count": len(ids)}


def tool_status(task_id: str) -> dict:
    if not _safe_task_id(task_id):
        return {"error": "invalid task_id"}
    path = _task_dir(task_id) / "status.json"
    text = _read_text(path)
    if not text:
        return {"error": "status not found", "task_id": task_id}
    try:
        return {"task_id": task_id, "status": json.loads(text)}
    except ValueError:
        return {"error": "status is not valid JSON", "task_id": task_id}


def tool_result(task_id: str) -> dict:
    if not _safe_task_id(task_id):
        return {"error": "invalid task_id"}
    for name in ("final/result.json", "result.json"):
        text = _read_text(_task_dir(task_id) / name)
        if text:
            try:
                return {"task_id": task_id, "result": json.loads(text)}
            except ValueError:
                return {"error": "result is not valid JSON", "task_id": task_id}
    return {"error": "result not found", "task_id": task_id}


def tool_queue() -> dict:
    text = _read_text(FOUND / "queue.json")
    if not text:
        return {"depth": 0, "max_depth": 0, "source": "absent"}
    try:
        data = json.loads(text)
        return {"depth": int(data.get("depth", 0)), "max_depth": int(data.get("max_depth", 0)), "source": "FOUNDATIONS/queue.json"}
    except (ValueError, TypeError):
        return {"depth": 0, "max_depth": 0, "source": "invalid"}


def tool_events(task_id: str, limit: int = 20) -> dict:
    if not _safe_task_id(task_id):
        return {"error": "invalid task_id"}
    try:
        count = min(max(1, int(limit)), 200)
    except (TypeError, ValueError):
        count = 20
    text = _read_text(_task_dir(task_id) / "events.jsonl")
    if not text:
        return {"task_id": task_id, "events": [], "count": 0}
    events = []
    for line in text.splitlines()[-count:]:
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except ValueError:
            events.append({"raw": line[:500]})
    return {"task_id": task_id, "events": events, "count": len(events)}


def call_tool(name: str, args: dict) -> dict:
    args = args if isinstance(args, dict) else {}
    if name == "info":
        return tool_info()
    if name == "capabilities":
        return tool_capabilities()
    if name == "health":
        return tool_health()
    if name == "schema":
        return tool_schema()
    if name == "modes":
        return tool_modes()
    if name == "agents":
        return tool_agents()
    if name == "tasks":
        return tool_tasks()
    if name == "status":
        return tool_status(str(args.get("task_id", "")))
    if name == "result":
        return tool_result(str(args.get("task_id", "")))
    if name == "queue":
        return tool_queue()
    if name == "events":
        return tool_events(str(args.get("task_id", "")), args.get("limit", 20))
    return {"error": "unknown tool", "tool": name}


def handle(message: dict) -> dict:
    method = message.get("method")
    request_id = message.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": request_id, "result": {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "peerforge-foundations", "version": "9.9"},
        }}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": request_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = message.get("params") if isinstance(message.get("params"), dict) else {}
        name = params.get("name", "")
        args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        payload = call_tool(name, args)
        return {"jsonrpc": "2.0", "id": request_id, "result": {
            "content": [{"type": "text", "text": json.dumps(payload, sort_keys=True)}],
            "isError": bool(isinstance(payload, dict) and payload.get("error")),
        }}
    if request_id is None:
        return {}
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": "method not found"}}


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except ValueError:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}) + "\n")
            sys.stdout.flush()
            continue
        if not isinstance(message, dict):
            continue
        response = handle(message)
        if response:
            sys.stdout.write(json.dumps(response, sort_keys=True) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
