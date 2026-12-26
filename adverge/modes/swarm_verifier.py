"""Mode: swarm_verifier — 5 generators + 1 verifier (Part 119, Fryxell).

Generators are independent; the verifier sees the *verification results* and
the drafts and selects a winner against an explicit threshold. The verifier
cannot overrule a failed verification gate.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Mapping

from adverge.convergence import composite_score, gate_pass
from adverge.agent_plan import resolve_plan
from adverge.modes._common import run_stage, write_final


def run(task_id: str, task_description: str, config: Mapping[str, Any],
        session_config: Mapping[str, Any], graph, cost_tracker,
        *, base: Path | None = None, task_dir: Path | None = None) -> Dict[str, Any]:
    task_dir = Path(task_dir) if task_dir else Path("tasks") / task_id
    cfg = config.get("modes", {}).get("swarm_verifier", {})
    n_generators = int(cfg.get("num_generators", 5)) if isinstance(cfg, dict) else 5
    threshold = float(cfg.get("verifier_threshold", 0.6)) if isinstance(cfg, dict) else 0.6

    plan = resolve_plan(config, "swarm_verifier", session_config,
                        minimum=2, maximum=10)
    roster = list(plan["selected"])
    generators = roster[:n_generators]
    verifier = roster[n_generators] if len(roster) > n_generators else roster[0]
    stage = run_stage(task_id, task_description, 0, config, session_config,
                      graph, cost_tracker, base=base, task_dir=task_dir,
                      agents=generators, rounds=1, do_critique=False)
    verification = stage.get("verification", {})
    scored = {agent: composite_score(result, config) for agent, result in verification.items()}
    passing = [agent for agent, result in verification.items() if gate_pass(result, config)]
    if passing:
        winner = max(passing, key=lambda agent: scored.get(agent, 0.0))
        verdict = "accepted"
    else:
        winner = max(scored, key=scored.get) if scored else stage.get("winner")
        verdict = "accepted_below_gate" if scored.get(winner, 0.0) >= threshold else "rejected"
    stage["winner"] = winner
    stage["verifier"] = {"agent": verifier, "verdict": verdict,
                         "scores": scored, "threshold": threshold,
                         "gate_passed": bool(passing)}
    status = "completed" if verdict == "accepted" else (
        "winner_selected" if winner else "failed")
    write_final(task_dir, task_id, "swarm_verifier", [stage], status=status)
    result = {"task_id": task_id, "mode": "swarm_verifier", "status": status,
              "generators": generators, "verifier": verifier, "plan": plan,
              "winner": winner, "verdict": verdict, "stages": [stage]}
    if cost_tracker is not None:
        result["cost"] = cost_tracker.status()
    return result