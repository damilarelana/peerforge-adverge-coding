"""Mode: swarm_relay — fixed generator/tester/fixer roles (Part 2, PAC-1..4).

Not deprecated. Roles come from ``session_config.roles`` first, then
``config.modes.swarm_relay.roles``; all three must name real agents.
"""
from __future__ import annotations

from pathlib import Path

from adverge.state_paths import tasks_dir
from typing import Any, Dict, Mapping

from adverge.config_loader import agent_index
from adverge.modes._common import run_stage, write_final


def resolve_roles(config: Mapping[str, Any],
                  session_config: Mapping[str, Any]) -> Dict[str, str]:
    roles = dict(session_config.get("roles") or {})
    base = config.get("modes", {}).get("swarm_relay", {})
    for key in ("generator", "tester", "fixer"):
        roles.setdefault(key, (base.get("roles", {}) or {}).get(key))
    index = agent_index(config)
    missing = [key for key in ("generator", "tester", "fixer") if not roles.get(key)]
    if missing:
        raise ValueError("swarm_relay requires roles: %s" % ", ".join(missing))
    unknown = [roles[key] for key in ("generator", "tester", "fixer")
               if roles[key] not in index]
    if unknown:
        raise ValueError("swarm_relay roles name unknown agents: %s"
                         % ", ".join(map(str, unknown)))
    return {key: roles[key] for key in ("generator", "tester", "fixer")}


def run(task_id: str, task_description: str, config: Mapping[str, Any],
        session_config: Mapping[str, Any], graph, cost_tracker,
        *, base: Path | None = None, task_dir: Path | None = None) -> Dict[str, Any]:
    task_dir = Path(task_dir) if task_dir else tasks_dir() / task_id
    roles = resolve_roles(config, session_config)
    agents = [roles["generator"], roles["tester"], roles["fixer"]]
    stage = run_stage(task_id, task_description, 0, config, session_config,
                      graph, cost_tracker, base=base, task_dir=task_dir,
                      agents=agents, rounds=1, do_critique=True)
    stage["roles"] = roles
    status = "completed" if stage.get("passed") else "failed"
    write_final(task_dir, task_id, "swarm_relay", [stage], status=status)
    result = {"task_id": task_id, "mode": "swarm_relay", "status": status,
              "roles": roles, "winner": stage.get("winner"),
              "stages": [stage], "agents": agents}
    if cost_tracker is not None:
        result["cost"] = cost_tracker.status()
    return result