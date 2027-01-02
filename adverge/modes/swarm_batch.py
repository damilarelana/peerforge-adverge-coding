"""Mode: swarm_batch — the compatibility entry point for the Batch capability.

The orchestration lives in ``adverge.orchestration.batch`` (the integral
BatchRunner): per-item scope and handoff, retry then quarantine, accepted-
artifact aggregation and partial success. This module keeps the legacy mode
id and result shape so the dispatcher and the capability compatibility path
keep working; it supplies the per-item AC-stage call.
"""
from __future__ import annotations

import json
from pathlib import Path

from adverge.state_paths import tasks_dir
from typing import Any, Dict, List, Mapping

from adverge.lib import extract_stages
from adverge.modes._common import run_stage, write_final
from adverge.orchestration.batch import BatchItem, BatchRunner
from adverge.orchestration.runtime import ActivityRegistry, snapshot_from


def run(task_id: str, task_description: str, config: Mapping[str, Any],
        session_config: Mapping[str, Any], graph, cost_tracker,
        *, base: Path | None = None, task_dir: Path | None = None) -> Dict[str, Any]:
    task_dir = Path(task_dir) if task_dir else tasks_dir() / task_id
    cfg = config.get("modes", {}).get("swarm_batch", {})
    max_subtasks = int(cfg.get("max_subtasks", 10)) if isinstance(cfg, dict) else 10
    decomposer = cfg.get("decomposer_agent", "opencode") if isinstance(cfg, dict) else "opencode"
    attempts = int(cfg.get("retry_attempts", 2)) if isinstance(cfg, dict) else 2
    subtasks = extract_stages(task_description)[:max_subtasks]
    subtasks = [task_description] if not subtasks else subtasks

    runtime = ActivityRegistry(
        task_id, workers=max(1, len(subtasks)),
        events_path=task_dir / "runtime" / "events.jsonl")

    stages: List[Dict[str, Any]] = []

    def run_one(item: BatchItem, attempt: int, scope) -> tuple:
        stage = run_stage(task_id, item.text, item.index, config, session_config,
                          graph, cost_tracker, base=base, task_dir=task_dir,
                          agents=[decomposer], rounds=1, do_critique=False)
        stages.append(stage)
        record = task_dir / "items" / ("%03d" % item.index) / "stage.json"
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(json.dumps(stage, indent=2, sort_keys=True, default=str)
                          + "\n", encoding="utf-8")
        return bool(stage.get("passed")), str(record), str(stage.get("error") or "")

    summary = BatchRunner(task_id=task_id, task_dir=task_dir, mode="swarm_batch",
                          run_one=run_one, max_attempts=attempts,
                          goal=task_description,
                          runtime=runtime).run(
        [BatchItem(index, text) for index, text in enumerate(subtasks)])

    # Each item is a child unit of the batch workflow: it records what kind of
    # work it is, so a mixed batch is not silently treated as one kind.
    from adverge.orchestration.patterns import classify_work

    item_rows: List[Dict[str, Any]] = []
    for row in summary["items"]:
        index = int(row["index"])
        question = subtasks[index] if 0 <= index < len(subtasks) else task_description
        unit = classify_work(question)
        item_rows.append(dict(row, question=question, work_kind=unit["kind"],
                              pattern=unit["pattern"],
                              work_kind_confidence=unit["confidence"]))
    summary["items"] = item_rows

    status = "completed" if summary["accepted"] else "failed"
    write_final(task_dir, task_id, "swarm_batch", stages, status=status)
    result = {"task_id": task_id, "mode": "swarm_batch", "status": status,
              "runtime": snapshot_from(runtime),
              "subtasks": len(subtasks), "decomposer": decomposer,
              "stages": stages, "batch": summary, "items": item_rows,
              "partial": bool(summary.get("partial"))}
    if cost_tracker is not None:
        result["cost"] = cost_tracker.status()
    return result
