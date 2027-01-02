"""Mode: swarm_rsi — the compatibility entry point for the RSI capability.

The integral loop lives in ``adverge.orchestration.rsi``: every trial gets its
own InvocationScope and handoff, a trial is accepted only with an existing
artifact and a finite measurement, and the knowledge summary is bounded. This
module keeps the legacy mode id and result shape; the trial strategy is a
candidate roster and the deterministic measurement is the stage composite.
"""
from __future__ import annotations

import json
from pathlib import Path

from adverge.state_paths import tasks_dir
from typing import Any, Dict, List, Mapping

from adverge.ledger import write_ledger_entry
from adverge.modes._common import run_stage, write_final
from adverge.modes.pool import pool_ids
from adverge.orchestration.rsi import RSIRunner, Trial


def _candidates(config: Mapping[str, Any], session_config: Mapping[str, Any],
                limit: int = 2) -> List[List[str]]:
    pool = pool_ids(config, "swarm_rsi")
    requested = [a for a in (session_config.get("agents") or []) if a in pool]
    base = requested or pool
    subsets: List[List[str]] = []
    for index in range(limit):
        rotated = base[index:] + base[:index]
        subset = rotated[:min(4, max(2, len(rotated)))]
        if subset not in subsets:
            subsets.append(subset)
    return subsets


def _score(stage: Mapping[str, Any]) -> float:
    values = list((stage.get("composite") or {}).values())
    if not values:
        raise ValueError("stage has no composite score to measure")
    return max(float(value) for value in values)


def _published_stage(stages: List[Mapping[str, Any]],
                     summary: Mapping[str, Any]):
    """The stage this run may publish, and why.

    PART 424: only an accepted trial is an improvement. A trial that merely
    scored highest, or one whose single favourable measurement did not survive
    re-evaluation, is not an answer; when nothing was accepted the baseline
    (first, pre-improvement) stage is what the run actually has. The
    `unaccepted_fallback` status exists only for a trial set with no baseline
    and no acceptance, and it is labelled so a reader can see it.
    """
    trial_rows = list(summary.get("results") or [])
    accepted_indexes = [index for index, row in enumerate(trial_rows)
                        if row.get("status") == "accepted"
                        and index < len(stages)]
    baseline_indexes = [index for index, row in enumerate(trial_rows)
                        if row.get("status") == "baseline"
                        and index < len(stages)]
    if accepted_indexes:
        return stages[accepted_indexes[-1]], "accepted"
    if baseline_indexes:
        return stages[baseline_indexes[0]], "baseline"
    return max(stages, key=_score), "unaccepted_fallback"


def run(task_id: str, task_description: str, config: Mapping[str, Any],
        session_config: Mapping[str, Any], graph, cost_tracker,
        inner_runner=None,
        *, base: Path | None = None, task_dir: Path | None = None) -> Dict[str, Any]:
    task_dir = Path(task_dir) if task_dir else tasks_dir() / task_id
    cfg = config.get("modes", {}).get("swarm_rsi", {})
    outer = cfg.get("outer_loop", {}) if isinstance(cfg, dict) else {}
    max_outer = max(1, min(2, int(outer.get("max_outer_rounds", 2))))
    threshold = float(outer.get("improvement_threshold", 0.02))
    rosters = _candidates(config, session_config, limit=max_outer)
    stages: List[Dict[str, Any]] = []

    def run_trial(trial: Trial, scope) -> Dict[str, Any]:
        roster = [part for part in trial.strategy.split(",") if part]
        stage = run_stage(task_id, task_description, trial.index, config,
                          session_config, graph, cost_tracker,
                          base=base, task_dir=task_dir, agents=roster,
                          rounds=1, do_critique=True)
        stages.append(stage)
        path = task_dir / "rsi" / "trials" / trial.trial_id / "stage.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(stage, indent=2, sort_keys=True, default=str)
                        + "\n", encoding="utf-8")
        return {
            "artifact": str(path),
            "knowledge": "roster=%s passed=%s" % (",".join(roster),
                                                  stage.get("passed")),
            "stage": stage,
        }

    trials = [Trial(index=index, description=task_description,
                    strategy=",".join(roster))
              for index, roster in enumerate(rosters, start=1)]
    summary = RSIRunner(
        task_id=task_id, task_dir=task_dir, mode="swarm_rsi",
        run_trial=run_trial,
        measure=lambda payload, trial: _score(payload["stage"]),
        max_trials=max_outer, accept_at=threshold,
        goal=task_description).run(trials)

    if not stages:
        result = {"task_id": task_id, "mode": "swarm_rsi", "status": "failed",
                  "outer_rounds": summary["trials"], "improvement": 0.0,
                  "accepted": False, "stages": [], "rsi": summary,
                  "error": "all RSI trials failed"}
        write_final(task_dir, task_id, "swarm_rsi", [], status="failed")
        return result

    best_score = summary["best"] if summary["best"] is not None else 0.0
    # Only an accepted trial may be published as the improvement (PART 424 /
    # AMS winner's curse): a trial that merely scored highest, or one whose
    # gain did not survive re-evaluation, is not an answer. When nothing was
    # accepted the baseline trial (the first, pre-improvement stage) is what
    # the run actually has.
    best, published_status = _published_stage(stages, summary)
    improvement = 0.0
    if len(stages) > 1 and summary["baseline"] is not None:
        improvement = best_score - float(summary["baseline"])
    status = "completed" if best.get("passed") else "failed"
    write_ledger_entry("rsi", task_id, {
        "outer_rounds": summary["trials"], "trials": summary["results"],
        "winner": best.get("winner"), "improvement": round(improvement, 6),
        "accepted": bool(summary["improved"]), "status": status})
    result = {"task_id": task_id, "mode": "swarm_rsi", "status": status,
              "outer_rounds": summary["trials"],
              "improvement": round(improvement, 6),
              "accepted": bool(summary["improved"]), "stages": [best],
              "rsi": summary,
              "published_status": published_status,
              "inner_mode": session_config.get("inner_mode",
                                               cfg.get("inner_mode", "swarm_convergence")
                                               if isinstance(cfg, dict) else "swarm_convergence")}
    if cost_tracker is not None:
        result["cost"] = cost_tracker.status()
    return result
