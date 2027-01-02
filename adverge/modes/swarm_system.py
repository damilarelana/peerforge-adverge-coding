"""Mode: swarm_system — the compatibility entry point for the System capability.

The integral layer lives in ``adverge.orchestration.system``: five fixed roles,
each with its own InvocationScope, bounded handoff and fresh context. This
module keeps the legacy mode id and the role map the dispatcher and receipts
expect.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from adverge.state_paths import tasks_dir
from typing import Any, Dict, Mapping

from adverge.modes._common import run_stage, write_final
from adverge.modes.pool import pool_ids
from adverge.orchestration.system import ROLES, SystemRunner


def run(task_id: str, task_description: str, config: Mapping[str, Any],
        session_config: Mapping[str, Any], graph, cost_tracker,
        *, base: Path | None = None, task_dir: Path | None = None) -> Dict[str, Any]:
    task_dir = Path(task_dir) if task_dir else tasks_dir() / task_id
    pool = pool_ids(config, "swarm_system")
    requested = [a for a in (session_config.get("agents") or []) if a in pool]
    roster = (requested or pool)[:len(ROLES)]
    if len(roster) < len(ROLES):
        raise ValueError("swarm_system requires five agents, roster has %d" % len(roster))
    role_map = dict(zip(ROLES, roster))
    stages: list[Dict[str, Any]] = []

    def run_role(role: str, handoff: Dict[str, Any], scope) -> Dict[str, Any]:
        prompt = (task_description + "\n\nSystem role: " + role +
                  "\nUpstream artifacts: " +
                  ", ".join(str(item) for item in (handoff.get("artifacts") or [])))
        stage = run_stage(task_id, prompt, ROLES.index(role), config,
                          session_config, graph, cost_tracker,
                          base=base, task_dir=task_dir,
                          agents=[role_map[role]], rounds=1, do_critique=False)
        stage["system_role"] = role
        stage["role_agent"] = role_map[role]
        stages.append(stage)
        path = task_dir / "system" / "roles" / (
            "%02d-%s" % (ROLES.index(role) + 1, role)) / "stage.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(stage, indent=2, sort_keys=True, default=str)
                        + "\n", encoding="utf-8")
        return {"artifact": str(path), "knowledge": "role=%s passed=%s" % (
            role, stage.get("passed")), "stage": stage}

    summary = SystemRunner(task_id=task_id, task_dir=task_dir,
                           run_role=run_role, goal=task_description).run()
    final = task_dir / "final" / "stage_output.md"
    best = stages[-1] if stages else None
    if best is not None:
        final.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copy(summary["roles"][-1]["artifact"], final)
        except (OSError, IndexError):
            pass
        write_final(task_dir, task_id, "swarm_system", [best],
                    status="completed" if summary["completed"] else "winner_selected")
    result = {
        "task_id": task_id, "mode": "swarm_system",
        "status": "completed" if summary["completed"] else "failed",
        "roles": role_map, "stages": stages, "system": summary,
        "final_output": str(final) if final.is_file() else "",
    }
    if cost_tracker is not None:
        result["cost"] = cost_tracker.status()
    return result
