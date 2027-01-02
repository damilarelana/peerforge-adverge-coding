"""Mode: swarm_reviewer — verification-gated mission review (Part 63).

A reviewer must accept the draft before it is returned. Acceptance is itself
gated: a reviewer cannot accept a draft whose verification failed
(reviewer gate is monotonically stricter than the tool suite).
"""
from __future__ import annotations

from pathlib import Path

from adverge.state_paths import tasks_dir
from typing import Any, Dict, Mapping

from adverge.convergence import gate_pass
from adverge.modes._common import run_stage, write_final


def run(task_id: str, task_description: str, config: Mapping[str, Any],
        session_config: Mapping[str, Any], graph, cost_tracker,
        *, base: Path | None = None, task_dir: Path | None = None) -> Dict[str, Any]:
    task_dir = Path(task_dir) if task_dir else tasks_dir() / task_id
    cfg = config.get("modes", {}).get("swarm_reviewer", {})
    reviewer = session_config.get("reviewer") or cfg.get("reviewer", "pi")
    author = session_config.get("author") or next(
        (str(a["id"]) for a in config.get("agents", []) if a.get("id") != reviewer), "opencode")
    rounds = int(cfg.get("max_review_rounds", 2)) if isinstance(cfg, dict) else 2
    stage = run_stage(task_id, task_description, 0, config, session_config,
                      graph, cost_tracker, base=base, task_dir=task_dir,
                      agents=[author, reviewer], rounds=max(1, min(3, rounds)),
                      do_critique=True)
    verification = stage.get("verification", {}).get(stage.get("winner"), {})
    accepted = bool(gate_pass(verification, config)) if verification else False
    stage["review"] = {"reviewer": reviewer, "author": author,
                       "accepted": accepted,
                       "blocking": 0 if accepted else 1}
    review_item = None
    if not accepted:
        # A blocking human gate must leave a real item in the existing Review
        # inbox, with bounded context/evidence, instead of only a word on the
        # run. The item is decided through /api/v3/review/{id}/decision and is
        # consumed at the next run boundary.
        try:
            from adverge.review import review_queue as _review_queue
            from adverge.runner import mode_handoff

            failing = []
            for key in ("pytest", "mypy_exit", "ruff_exit", "proof_all_passed",
                        "property_canary_passed", "canary_all_failed",
                        "coverage_line", "coverage_branch", "verification_passed"):
                if isinstance(verification, dict) and key in verification:
                    failing.append("%s=%s" % (key, verification.get(key)))
            review_item = _review_queue.produce(
                task_dir,
                item_id="review-%s-s0" % task_id,
                reason=str(stage.get("error") or "verification gate blocked acceptance"),
                title="Reviewer gate blocked %s" % task_id,
                summary=("The verification gate did not accept the winner %s. "
                         "Approve to continue or reject with a reason."
                         % (stage.get("winner") or "unknown")),
                agent=reviewer,
                mode="swarm_reviewer",
                task_id=task_id,
                requested="approve or reject",
                risk="high",
                evidence={
                    "winner": stage.get("winner"),
                    "verification": verification if isinstance(verification, dict) else {},
                    "failing": failing,
                    "rounds": len(stage.get("verification", {})) if isinstance(
                        stage.get("verification"), dict) else 0,
                },
            )
            stage["review"]["review_item_id"] = review_item["id"]
            mode_handoff.record_phase(
                task_dir, phase="review", status="blocked",
                pending=["decide review item %s" % review_item["id"]],
                evidence=["review_queue.json:%s" % review_item["id"]])
        except Exception as exc:  # noqa: BLE001 - a failed write is recorded, not hidden
            stage["review"]["review_item_error"] = str(exc)
    # A failed verification gate cannot be reported as a selected winner: the
    # human review item is the stop, and the artifact stays on disk for it.
    status = "completed" if accepted else "failed"
    stage["verification_passed"] = accepted
    if not accepted and str(stage.get("status")) in ("winner_selected", "completed"):
        stage["status"] = "failed"
    write_final(task_dir, task_id, "swarm_reviewer", [stage], status=status)
    result = {"task_id": task_id, "mode": "swarm_reviewer", "status": status,
              "reviewer": reviewer, "accepted": accepted,
              "verification_passed": accepted, "stages": [stage]}
    if not accepted:
        result["reason"] = "verification gate failed for the selected draft"
    if review_item is not None:
        result["review_item_id"] = review_item["id"]
        result["review_required"] = True
    if cost_tracker is not None:
        result["cost"] = cost_tracker.status()
    return result