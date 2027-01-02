"""Mode: swarm_sidekick — one main agent, one adversarial sidekick (Part 2)."""
from __future__ import annotations

from pathlib import Path

from adverge.state_paths import tasks_dir
from typing import Any, Dict, Mapping

from adverge.modes._common import run_stage, write_final


def run(task_id: str, task_description: str, config: Mapping[str, Any],
        session_config: Mapping[str, Any], graph, cost_tracker,
        *, base: Path | None = None, task_dir: Path | None = None) -> Dict[str, Any]:
    task_dir = Path(task_dir) if task_dir else tasks_dir() / task_id
    cfg = config.get("modes", {}).get("swarm_sidekick", {})
    main_agent = session_config.get("main_agent") or cfg.get(
        "main_agent", "opencode")
    sidekick = session_config.get("sidekick_agent") or cfg.get("sidekick_agent", "opencode")
    agents = [main_agent, sidekick]
    rounds = int(cfg.get("max_review_rounds", 2)) if isinstance(cfg, dict) else 2
    stage = run_stage(task_id, task_description, 0, config, session_config,
                      graph, cost_tracker, base=base, task_dir=task_dir,
                      agents=agents, rounds=max(1, min(3, rounds)),
                      do_critique=True)
    status = "completed" if stage.get("passed") else "failed"
    stage["verification_passed"] = bool(stage.get("passed"))
    if not stage.get("passed") and str(stage.get("status")) == "winner_selected":
        stage["status"] = "failed"
    write_final(task_dir, task_id, "swarm_sidekick", [stage], status=status)
    result = {"task_id": task_id, "mode": "swarm_sidekick", "status": status,
              "main_agent": main_agent, "sidekick_agent": sidekick,
              "winner": stage.get("winner"), "passed": bool(stage.get("passed")),
              "stages": [stage]}
    if status != "completed":
        result["reason"] = "verification gate failed for the selected draft"
    if cost_tracker is not None:
        result["cost"] = cost_tracker.status()
    return result