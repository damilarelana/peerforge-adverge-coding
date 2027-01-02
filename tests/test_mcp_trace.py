"""MCP, trace, and atomic-commit contracts (Parts 66, 76, 213, 220)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from adverge.mcp.server import Server, serve
from adverge.mcp.structural_tools import default_registry
from adverge.mcp.tools import Tool, ToolError, ToolRegistry
from adverge.persistence.atomic_commit import (CommitError, atomic_write,
                                               commit_manifest, verify,
                                               verify_manifest)
from adverge.security.canonical import sha256_hex
from adverge.trace.builder import build, from_file
from adverge.trace.maze_engine import build_maze, find_path, from_execugraph
from adverge.trace.session_logger import SessionLogger
from adverge.trace.tree import build_tree, path_to
from adverge.trace.verdict_engine import evaluate_result, verdict

PASSING = {"agent_id": "opencode", "pytest": 0, "coverage_line": 0.9,
           "coverage_branch": 0.8, "canary_all_failed": True,
           "mypy_exit": 0, "ruff_exit": 0, "cyclomatic_complexity": 3.0}

GRAPH = {
    "nodes": {"START": {}, "A": {}, "B": {}, "FINAL_OUTPUT": {}, "ORPHAN": {}},
    "edges": [["START", "A"], ["START", "B"], ["A", "FINAL_OUTPUT"],
              ["B", "FINAL_OUTPUT"]],
}


def test_tool_registry_validates_and_refuses_writes():
    registry = ToolRegistry()
    registry.register(Tool("repo_list", "list", lambda args: {"ok": 1},
                           {"type": "object",
                            "properties": {"limit": {"type": "integer"}}}))
    assert registry.names() == ["repo_list"]
    assert registry.call("repo_list", {"limit": 2})["ok"] is True
    assert registry.call("repo_list", {"bogus": 1})["ok"] is False
    assert registry.call("missing")["ok"] is False
    with pytest.raises(ToolError):
        registry.register(Tool("repo_list", "dup", lambda args: None))
    with pytest.raises(ToolError):
        Tool("writer", "write", lambda args: None, read_only=False)
    with pytest.raises(ToolError):
        Tool("bad name!", "x", lambda args: None)


def test_mcp_server_jsonrpc_surface():
    registry = ToolRegistry()
    registry.register(Tool("echo", "echo", lambda args: args.get("v"),
                           {"type": "object", "required": ["v"],
                            "properties": {"v": {"type": "string"}}}))
    server = Server(registry)
    init = server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert init["result"]["serverInfo"]["name"] == "peerforge-adverge"
    listing = server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert listing["result"]["tools"][0]["name"] == "echo"
    called = server.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                            "params": {"name": "echo", "arguments": {"v": "hi"}}})
    assert called["result"]["isError"] is False
    assert json.loads(called["result"]["content"][0]["text"]) == "hi"
    bad = server.handle({"jsonrpc": "2.0", "id": 4, "method": "nope"})
    assert bad["error"]["code"] == -32601
    invalid = server.handle({"jsonrpc": "2.0", "id": 5, "method": "tools/call",
                             "params": {}})
    assert invalid["error"]["code"] == -32602


def test_mcp_stdio_loop_reads_lines():
    registry = ToolRegistry()
    registry.register(Tool("ping_tool", "x", lambda args: "pong"))
    from io import StringIO

    source = StringIO('{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n')
    sink = StringIO()
    assert serve(registry, stdin=source, stdout=sink) == 0
    response = json.loads(sink.getvalue().strip())
    assert response["result"]["tools"][0]["name"] == "ping_tool"


def test_structural_registry_exposes_eleven_read_only_tools(tmp_path):
    (tmp_path / "mod.py").write_text("def target() -> int:\n    return 1\n")
    registry = default_registry(tmp_path, ledger_root=tmp_path / "ledger")
    assert len(registry.names()) == 11
    found = registry.call("repo_find_symbol", {"name": "target"})
    assert found["ok"] and found["result"]["matches"][0]["path"] == "mod.py"
    tree = registry.call("repo_tree", {"limit": 5})
    assert tree["ok"] and tree["result"]["count"] >= 1
    config = registry.call("config_summary")
    assert config["ok"] and config["result"]["mode"] == "swarm_convergence"


def test_trace_builder_groups_spans(tmp_path):
    events = [{"seq": 1, "ts": "t", "type": "graph_transition", "node": "START"},
              {"seq": 2, "ts": "t", "type": "graph_transition", "node": "START"},
              {"seq": 3, "ts": "t", "type": "phase", "node": "A"}]
    trace = build(events)
    assert trace.events == 3 and len(trace.spans) == 2
    assert trace.spans[0].start_seq == 1 and trace.spans[0].end_seq == 2
    summary = trace.summary()
    assert summary["spans"] == 2 and summary["by_kind"]["graph_transition"] == 1

    path = tmp_path / "events.jsonl"
    path.write_text("\n".join(json.dumps(event) for event in events) + "\n")
    assert from_file(path).events == 3
    assert from_file(tmp_path / "absent.jsonl").events == 0


def test_session_logger_continues_sequence(tmp_path):
    logger = SessionLogger(tmp_path / "session.jsonl")
    logger.append("graph", {"node": "START"})
    logger.append("graph", {"node": "A"})
    assert [event["seq"] for event in logger.events()] == [1, 2]
    reopened = SessionLogger(tmp_path / "session.jsonl")
    assert reopened.append("cost", {"usd": 0.1})["seq"] == 3
    assert reopened.count() == 3
    assert reopened.tail(1)[0]["kind"] == "cost"


def test_verdict_engine_is_fail_closed():
    assert verdict([])["verdict"] == "UNKNOWN"
    passing = verdict([PASSING])
    assert passing["verdict"] == "PASS"
    failing = verdict([dict(PASSING, pytest=1)])
    assert failing["verdict"] == "FAIL" and failing["failures"]
    assert evaluate_result(dict(PASSING, canary_all_failed=False))["ok"] is False
    assert evaluate_result(dict(PASSING, coverage_line=0.1))["ok"] is False


def test_maze_and_tree_projections():
    maze = build_maze(GRAPH)
    assert maze["reachable"] == 4 and maze["orphans"] == ["ORPHAN"]
    assert maze["depth"]["FINAL_OUTPUT"] == 2
    assert find_path(GRAPH, "START", "FINAL_OUTPUT") == ["START", "A", "FINAL_OUTPUT"]
    assert find_path(GRAPH, "START", "ORPHAN") == []
    assert from_execugraph(GRAPH)["nodes"] >= 4

    tree = build_tree(GRAPH)
    assert tree["shared"] and tree["shared"][0]["node"] == "FINAL_OUTPUT"
    assert tree["orphans"] == ["ORPHAN"]
    assert path_to(GRAPH, "A") == ["START", "A"]
    assert path_to(GRAPH, "ORPHAN") == []


def test_atomic_commit_and_manifest(tmp_path):
    result = atomic_write(tmp_path / "a.txt", "hello")
    assert result["sha256"] == sha256_hex(b"hello")
    assert verify(tmp_path / "a.txt", result["sha256"])["ok"] is True
    assert verify(tmp_path / "missing.txt", "x")["ok"] is False
    manifest = tmp_path / "manifest.json"
    report = commit_manifest({tmp_path / "b.txt": "one",
                              tmp_path / "c.txt": "two"}, manifest=manifest)
    assert report["count"] == 2
    check = verify_manifest(manifest)
    assert check["ok"] is True and check["count"] == 2
    (tmp_path / "b.txt").write_text("tampered")
    assert verify_manifest(manifest)["ok"] is False