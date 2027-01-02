"""Mode: swarm_convergence — the canonical adversarial convergence loop (Parts 3, 9).

Generates across 2-4 harnesses, runs GENERATE/CRITIQUE/REVISE/VERIFY for up to
three rounds, and falls back to the scored tiebreaker (40/25/20/15) when the
round ceiling is reached.
"""
from __future__ import annotations

import json
from pathlib import Path

from adverge.state_paths import tasks_dir
from typing import Any, Dict, List, Mapping

from adverge.modes._common import max_rounds, run_stage, write_final
from adverge.agent_plan import resolve_plan


def run(task_id: str, task_description: str, config: Mapping[str, Any],
        session_config: Mapping[str, Any], graph, cost_tracker,
        *, base: Path | None = None, task_dir: Path | None = None) -> Dict[str, Any]:
    task_dir = Path(task_dir) if task_dir else tasks_dir() / task_id
    modes_cfg = config.get("modes", {}).get("swarm_convergence", {})
    maximum = int(modes_cfg.get("max_agents", 4)) if isinstance(modes_cfg, dict) else 4
    minimum = int(modes_cfg.get("min_agents", 2)) if isinstance(modes_cfg, dict) else 2
    plan = resolve_plan(config, "swarm_convergence", session_config,
                        minimum=minimum, maximum=maximum)
    agents = list(plan["selected"])

    from adverge.orchestration.task_coordination import TaskTreeRun

    coordination = TaskTreeRun.for_run(
        config=config, session=session_config, task_id=str(task_id),
        task_dir=task_dir, goal=str(task_description or ""),
        lead="convergence-lead", default_enabled=True)
    stages: List[Dict[str, Any]] = []
    for stage_index, (stage_text) in enumerate(_stages(task_description)):
        stage = run_stage(task_id, stage_text, stage_index, config,
                          session_config, graph, cost_tracker,
                          base=base, task_dir=task_dir, agents=agents,
                          rounds=max_rounds(config), do_critique=True,
                          coordination=coordination)
        # Freeze the plan with the stage so planned vs actual is comparable.
        stage["plan"] = plan
        stage["actual_agents"] = list(stage.get("agents") or agents)
        stages.append(stage)
    coordination.finish()

    for stage in stages:
        stage["verification_passed"] = bool(stage.get("passed"))
        if not stage.get("passed") and str(stage.get("status")) == "winner_selected":
            stage["status"] = "failed"
    all_passed = all(stage.get("passed") for stage in stages)
    # A stage that produced a winner whose verification failed is not a
    # selected success: report the run as failed and keep every stage output.
    status = "completed" if all_passed else "failed"
    write_final(task_dir, task_id, "swarm_convergence", stages, status=status)
    result = {
        "task_id": task_id, "mode": "swarm_convergence", "status": status,
        "verification_passed": all_passed,
        "winner": stages[-1].get("winner") if stages else None,
        "agents": agents, "plan": plan,
        "stages": [{key: value for key, value in stage.items() if key != "verification"}
                   for stage in stages],
        "verification": {str(stage.get("stage")): stage.get("verification")
                         for stage in stages},
        "converged": all(stage.get("converged") for stage in stages),
        "rounds": max((stage.get("rounds", 0) for stage in stages), default=0),
        "coordination": coordination.summary(),
    }
    if cost_tracker is not None:
        result["cost"] = cost_tracker.status()
    try:
        tmp = task_dir / "result.json.tmp"
        tmp.write_text(json.dumps(result, indent=2, sort_keys=True,
                                  default=str) + "\n", encoding="utf-8")
        tmp.replace(task_dir / "result.json")
    except OSError:
        pass
    return result


def _stages(task_description: str) -> List[str]:
    from adverge.lib import extract_stages
    stages = extract_stages(task_description, bullets=False)
    return stages or [task_description]