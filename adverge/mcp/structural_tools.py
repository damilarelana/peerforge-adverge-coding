"""Structural tools exposed over MCP (Part 213).

Eleven tools, all read-only: repository listing, symbol lookup, grep, bounded
reads, blast radius, ledger summary, task listing, invariant report, config
summary, and provider status. Every result is JSON-serialisable and bounded.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from adverge.mcp.tools import Tool, ToolRegistry

LIMITS = {"files": 100, "symbols": 20, "grep": 50, "read_bytes": 200_000}


def default_registry(root: Path | str = ".", *,
                     ledger_root: Path | str = "ledger") -> ToolRegistry:
    from adverge.api.facade import Facade
    from adverge.api.repo_query import RepoQuery

    repo = RepoQuery(root)
    facade = Facade(root, ledger_root=ledger_root)

    def list_files(args: Dict[str, Any]) -> Dict[str, Any]:
        limit = int(args.get("limit", LIMITS["files"]))
        return {"files": repo.list_files(suffix=str(args.get("suffix", "")),
                                         limit=limit)}

    def find_symbol(args: Dict[str, Any]) -> Dict[str, Any]:
        return {"matches": repo.find_symbol(str(args["name"]),
                                            limit=int(args.get("limit", LIMITS["symbols"])))}

    def grep(args: Dict[str, Any]) -> Dict[str, Any]:
        return {"matches": repo.grep(str(args["pattern"]),
                                     limit=int(args.get("limit", LIMITS["grep"])))}

    def read_file(args: Dict[str, Any]) -> Dict[str, Any]:
        return repo.read(str(args["path"]), max_bytes=LIMITS["read_bytes"])

    def blast_radius(args: Dict[str, Any]) -> Dict[str, Any]:
        from adverge.overlays.import_graph import blast_radius as radius
        from adverge.overlays.import_graph import build

        graph = build(root)
        return radius(graph, str(args["node"]), depth=int(args.get("depth", 2)))

    def ledger_summary(args: Dict[str, Any]) -> Dict[str, Any]:
        return facade.ledger.summary()

    def list_tasks(args: Dict[str, Any]) -> Dict[str, Any]:
        return facade.info()["tasks"]

    def invariants(args: Dict[str, Any]) -> Dict[str, Any]:
        from adverge.invariants.engine import InvariantEngine, core_invariants

        return InvariantEngine(core_invariants(Path(ledger_root))).run()

    def config_summary(args: Dict[str, Any]) -> Dict[str, Any]:
        from adverge.config_loader import load_global_config

        config = load_global_config()
        return {"mode": config.get("mode"),
                "agents": [agent.get("id") for agent in config.get("agents", [])],
                "modes": sorted(config.get("modes", {}))}

    def provider_status(args: Dict[str, Any]) -> Dict[str, Any]:
        import os

        from adverge.config_loader import load_global_config

        config = load_global_config()
        rows = []
        for agent in config.get("agents", []):
            env = agent.get("api_key_env", "")
            rows.append({"agent": agent.get("id"),
                         "key_state": "present" if os.getenv(env, "") else "missing"})
        return {"providers": rows}

    def repo_tree(args: Dict[str, Any]) -> Dict[str, Any]:
        return repo.tree(limit=int(args.get("limit", LIMITS["files"])))

    registry = ToolRegistry()
    entries = [
        ("repo_list_files", "List repository files", list_files,
         {"type": "object", "properties": {"suffix": {"type": "string"},
                                            "limit": {"type": "integer"}}}),
        ("repo_tree", "Bounded repository tree", repo_tree,
         {"type": "object", "properties": {"limit": {"type": "integer"}}}),
        ("repo_find_symbol", "Find a def/class by name", find_symbol,
         {"type": "object", "required": ["name"],
          "properties": {"name": {"type": "string"},
                         "limit": {"type": "integer"}}}),
        ("repo_grep", "Search with a regular expression", grep,
         {"type": "object", "required": ["pattern"],
          "properties": {"pattern": {"type": "string"},
                         "limit": {"type": "integer"}}}),
        ("repo_read_file", "Bounded text read", read_file,
         {"type": "object", "required": ["path"],
          "properties": {"path": {"type": "string"}}}),
        ("repo_blast_radius", "Reverse import blast radius", blast_radius,
         {"type": "object", "required": ["node"],
          "properties": {"node": {"type": "string"},
                         "depth": {"type": "integer"}}}),
        ("ledger_summary", "Reduced ledger summary", ledger_summary,
         {"type": "object", "properties": {}}),
        ("task_list", "List task ids", list_tasks,
         {"type": "object", "properties": {}}),
        ("invariant_report", "Run core invariants", invariants,
         {"type": "object", "properties": {}}),
        ("config_summary", "Effective mode/agents/modes", config_summary,
         {"type": "object", "properties": {}}),
        ("provider_status", "Key presence per agent (never values)", provider_status,
         {"type": "object", "properties": {}}),
    ]
    for name, description, handler, schema in entries:
        registry.register(Tool(name, description, handler, schema))
    return registry