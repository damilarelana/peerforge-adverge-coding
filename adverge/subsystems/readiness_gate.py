"""Readiness gate — fail before a run, not during it (Part 26).

Blockers are returned as data; the orchestrator refuses to dispatch when any
blocker exists. Every check is cheap and side-effect free except creating the
task directory (which the orchestrator already did).
"""
from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

from adverge.state_paths import tasks_dir
from typing import Any, Dict, List, Mapping, Tuple

REQUIRED_TOOLS = ("pytest", "coverage", "mypy", "ruff", "radon")
MIN_FREE_MB = 100


def _tool_available(name: str) -> bool:
    if shutil.which(name):
        return True
    return importlib.util.find_spec(name) is not None


def validate_readiness(task_id: str, config: Mapping[str, Any],
                       task_dir: Path | None = None, *,
                       check_task: bool = True) -> Tuple[bool, List[Dict[str, Any]]]:
    """Return ``(ready, blockers)``; blockers carry code + detail.

    ``check_task=False`` is the preflight read: it asks whether the machine and
    the routes can start a run, not whether a task directory exists yet.
    """
    task_dir = Path(task_dir) if task_dir else tasks_dir() / task_id
    blockers: List[Dict[str, Any]] = []

    if check_task:
        task_md = task_dir / "task.md"
        if not task_md.exists():
            blockers.append({"code": "TASK_MISSING", "detail": str(task_md)})
        elif not task_md.read_text(encoding="utf-8", errors="replace").strip():
            blockers.append({"code": "TASK_EMPTY", "detail": str(task_md)})

    agents = config.get("agents", [])
    if not agents:
        blockers.append({"code": "NO_AGENTS", "detail": "config.agents is empty"})
    from adverge.routing import ac_routing
    for agent in agents:
        if not agent.get("id"):
            blockers.append({"code": "AGENT_INVALID", "detail": str(agent)[:120]})
        try:
            route = ac_routing.validate_agent_route(agent, config)
        except Exception as exc:  # an unreadable route fails closed
            route = {"ok": False, "reason": "route is unreadable: %s" % exc}
        if not route.get("ok"):
            reason = str(route.get("reason") or "route_unavailable")
            code = ("ROUTE_BLOCKED" if reason.startswith("route_unavailable")
                    else "AGENT_ROUTE")
            blockers.append({"code": code, "id": agent.get("id"),
                             "detail": reason})

    for tool in REQUIRED_TOOLS:
        if not _tool_available(tool):
            blockers.append({"code": "TOOL_MISSING", "tool": tool,
                             "detail": "required verification tool absent"})

    try:
        usage = shutil.disk_usage(str(task_dir if task_dir.exists() else Path(".")))
        free_mb = usage.free / (1024 * 1024)
        if free_mb < MIN_FREE_MB:
            blockers.append({"code": "DISK_LOW", "detail": "%.0f MB free" % free_mb})
    except OSError as exc:
        blockers.append({"code": "DISK_UNKNOWN", "detail": str(exc)})

    if not isinstance(config.get("mode", "swarm_convergence"), str):
        blockers.append({"code": "MODE_INVALID", "detail": str(config.get("mode"))})
    return (not blockers), blockers