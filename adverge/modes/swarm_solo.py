"""Mode: swarm_solo — one agent, one draft, one verification pass (Part 2).

AG3: the solo default is ``preferred_agent``, not a random draw. A hard
failure (no draft from a live provider, a timeout, or a spawn error) advances
to the saved fallback order, and every attempt is recorded. The result names
the agent that actually produced the stage; a later attempt is never relabelled
as the first.
"""
from __future__ import annotations

from pathlib import Path

from adverge.state_paths import tasks_dir
from typing import Any, Dict, List, Mapping

from adverge.modes._common import run_stage, write_final
from adverge.agent_plan import resolve_plan


def _hard_failure(stage: Mapping[str, Any]) -> bool:
    """True only when the provider failed to produce a draft.

    A verification failure is the pipeline's verdict on a draft that exists;
    retrying it with another agent would be a second opinion, not a fallback.
    Gate/integrity refusals must stop, not be masked by a retry.
    """
    error = str(stage.get("error") or "")
    if not error:
        return False
    lowered = error.lower()
    if error == "no drafts generated":
        return True
    # A timeout, provider refusal, or spawn failure is the provider's failure.
    # A verification verdict or a control-plane refusal is not: retrying those
    # would be a second opinion or a bypass, not a fallback.
    return any(token in lowered for token in
               ("timeout", "timed out", "provider", "refus", "spawn",
                "harness call", "connection"))


def run(task_id: str, task_description: str, config: Mapping[str, Any],
        session_config: Mapping[str, Any], graph, cost_tracker,
        *, base: Path | None = None, task_dir: Path | None = None) -> Dict[str, Any]:
    task_dir = Path(task_dir) if task_dir else tasks_dir() / task_id
    plan = resolve_plan(config, "swarm_solo", session_config,
                        minimum=1, maximum=1)
    selected = list(plan.get("selected") or [])
    # The exact selection is the first attempt; the saved fallback order is
    # bounded by the pool and never expanded to an agent outside it.
    candidates: List[str] = []
    for name in selected + list(plan.get("fallback") or []):
        if name and name not in candidates:
            candidates.append(name)

    attempts: List[Dict[str, Any]] = []
    stages: List[Dict[str, Any]] = []
    actual = None
    final_stage: Dict[str, Any] | None = None
    for number, agent in enumerate(candidates, start=1):
        try:
            stage = run_stage(task_id, task_description, 0, config, session_config,
                              graph, cost_tracker, base=base, task_dir=task_dir,
                              agents=[agent], rounds=1, do_critique=False)
        except Exception as exc:  # a spawn error is a hard fallback trigger
            attempts.append({"agent": agent, "attempt": number,
                             "status": "error", "error": str(exc)})
            continue
        stages.append(stage)
        final_stage = stage
        status = "passed" if stage.get("passed") else (
            "failed" if stage.get("error") else "verification_failed")
        attempts.append({"agent": agent, "attempt": number, "status": status,
                         "error": stage.get("error")})
        if not _hard_failure(stage):
            actual = agent
            break

    if final_stage is None:
        final_stage = {"stage": 0, "status": "failed",
                       "error": "no drafts generated", "agents": candidates[:1],
                       "plan": plan, "agent_attempts": attempts}
    stage_status = "completed" if final_stage.get("passed") else "failed"
    # Persist the frozen plan and the attempts with the run record.
    final_stage["plan"] = plan
    final_stage["agent_attempts"] = attempts
    if actual:
        final_stage["actual_agent"] = actual
        final_stage["producer"] = actual
    winner = final_stage.get("winner")
    write_final(task_dir, task_id, "swarm_solo", [final_stage], status=stage_status)
    result = {
        "task_id": task_id, "mode": "swarm_solo", "status": stage_status,
        "winner": winner, "stages": [final_stage], "agents": candidates[:1],
        "plan": plan, "agent_attempts": attempts,
        "actual_agent": actual, "producer": actual or winner,
    }
    if cost_tracker is not None:
        result["cost"] = cost_tracker.status()
    return result
