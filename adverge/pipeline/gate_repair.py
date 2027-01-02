"""Automatic gate -> owning-stage repair for `run_pipeline`.

When ``apply_workflow_gate`` blocks a run, this module routes the structured
adversarial findings to the owning content stage (the repository's REVISE
stage), re-enters only that stage with the original stage output, canonical
upstream task context and the structured problems/suggested solutions, writes
the repaired final artifact, and re-runs the workflow gate in bounded rounds.

The loop preserves untouched files, records one lineage, stops on PASS, no
progress or oscillation, restores the best revision, and never manufactures a
PASS. Security/process/deterministic findings stay blocking/escalated rather
than being sent to a prose rewrite.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from adverge.literature import repair as stage_repair

SCHEMA = "adverge.pipeline_gate_repair/1"
DEFAULT_MAX_ROUNDS = 2
HARD_BLOCKING_MAX_ROUNDS = 4
ARTIFACT_CANDIDATES = (
    "final/stage_output.md",
    "final_output.md",
    "report.md",
    "result.md",
    "output.md",
)


def _owner():
    from adverge.pipeline import stage_owner

    return stage_owner


def _repair_settings(config: Optional[Mapping[str, Any]],
                     session_config: Optional[Mapping[str, Any]]) -> Tuple[bool, int, str]:
    if os.environ.get("ADVERGE_ADVERSARIAL_AUTO", "").strip().lower() in {
            "0", "false", "off", "no"}:
        return False, 0, "env_disabled"
    if isinstance(session_config, Mapping) and session_config.get("_skip_adversarial_repair"):
        return False, 0, "session_disabled"
    block = ((config or {}).get("adversarial_gate")
             if isinstance(config, Mapping) else None)
    block = block if isinstance(block, Mapping) else {}
    repair_cfg = block.get("repair")
    repair_cfg = repair_cfg if isinstance(repair_cfg, Mapping) else {}
    if repair_cfg.get("enabled") is False or block.get("repair") is False:
        return False, 0, "config_disabled"
    raw = repair_cfg.get("max_rounds", block.get("max_repair_rounds",
                                                 DEFAULT_MAX_ROUNDS))
    try:
        rounds = int(raw)
    except (TypeError, ValueError):
        rounds = DEFAULT_MAX_ROUNDS
    rounds = max(0, min(HARD_BLOCKING_MAX_ROUNDS, rounds))
    if rounds <= 0:
        return False, 0, "zero_rounds"
    return True, rounds, ""


def _blocking_verdicts(config: Optional[Mapping[str, Any]]) -> set:
    block = ((config or {}).get("adversarial_gate")
             if isinstance(config, Mapping) else None)
    block = block if isinstance(block, Mapping) else {}
    configured = block.get("blocking_verdicts")
    if block.get("blocking") is False:
        return set()
    if configured is None:
        return {"FAIL", "NEEDS_REVIEW"}
    if isinstance(configured, str):
        return {configured.upper()}
    return {str(value).upper() for value in configured}


def _route_report(report: Mapping[str, Any]) -> Dict[str, Any]:
    owner = _owner()
    return stage_repair.route_adversarial_report(
        report,
        default_stage=str(owner.OWNING_STAGE),
        stage_map=getattr(owner, "STAGE_MAP", None),
    )


def _evaluation_from_report(report: Mapping[str, Any]) -> Dict[str, Any]:
    routed = _route_report(report)
    verdict = str(report.get("verdict") or "FAIL").upper()
    blocking_count = int(report.get("blocking_count") or 0)
    if verdict not in ("PASS", "PASS_WITH_NOTES") and blocking_count == 0:
        blocking_count = len(routed.get("tickets") or [])
    return {
        "verdict": verdict,
        "blocking_count": blocking_count,
        "tickets": list(routed.get("tickets") or []),
        "limits": [],
        "spec_gaps": list(routed.get("spec_gaps") or []),
        "escalations": [],
    }


def _resolve_path(value: Any, base: Optional[Path] = None) -> Optional[Path]:
    text = str(value or "").strip()
    if not text:
        return None
    path = Path(text).expanduser()
    if not path.is_absolute() and base is not None:
        candidate = base / path
        if candidate.exists():
            path = candidate
    return path


def _artifact_path(report: Mapping[str, Any], result: Mapping[str, Any],
                   base: Optional[Path] = None) -> Optional[Path]:
    artifact = report.get("artifact")
    if isinstance(artifact, Mapping):
        path = _resolve_path(artifact.get("path"), base)
        if path is not None and path.is_file():
            return path
    final_output = result.get("final_output")
    path = _resolve_path(final_output, base)
    if path is not None and path.is_file():
        return path
    if base is not None:
        for rel in ARTIFACT_CANDIDATES:
            candidate = base / rel
            if candidate.is_file():
                return candidate
    return None


def _write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def _stage_context(result: Mapping[str, Any], task_dir: Optional[Path],
                   task_id: str, task_description: str,
                   config: Optional[Mapping[str, Any]],
                   session_config: Optional[Mapping[str, Any]]
                   ) -> Tuple[Optional[Dict[str, Any]], str]:
    report_receipt = result.get("adversarial_review")
    if not isinstance(report_receipt, Mapping):
        return None, "no_adversarial_receipt"
    base = Path(task_dir).resolve() if task_dir is not None else Path.cwd()
    path = _artifact_path(report_receipt, result, base)
    if path is None or not path.is_file():
        return None, "reviewed_artifact_unknown"
    owner = _owner()
    accepts = getattr(owner, "accepts_artifact", None)
    if callable(accepts) and not accepts(path, result, base):
        return None, "reviewed_artifact_not_owned"
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None, "unreadable_reviewed_artifact"
    if not text.strip():
        return None, "empty_reviewed_artifact"
    return {
        "task_id": task_id,
        "task_description": task_description,
        "task_dir": base,
        "artifact_path": path,
        "initial_text": text,
        "result": result,
        "config": dict(config or {}),
        "session_config": dict(session_config or {}),
        "report_receipt": dict(report_receipt),
    }, ""


def _digest(value: Any) -> str:
    if isinstance(value, str):
        payload = value
    else:
        payload = json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _artifact_sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _snapshot_files(paths: Sequence[Path]) -> Dict[str, bytes]:
    out: Dict[str, bytes] = {}
    for path in paths:
        try:
            if path.is_file():
                out[str(path)] = path.read_bytes()
        except OSError:
            pass
    return out


def _restore_files(snapshot: Mapping[str, bytes]) -> None:
    for name, data in snapshot.items():
        try:
            Path(name).write_bytes(data)
        except OSError:
            pass


def _candidate_for_gate(result: Mapping[str, Any], artifact_path: Path) -> Dict[str, Any]:
    candidate = dict(result)
    for key in ("adversarial_review", "adversarial_review_blocked",
                "gate_repair", "previous_status"):
        candidate.pop(key, None)
    candidate["status"] = str(result.get("previous_status")
                              or result.get("status") or "completed")
    candidate["final_output"] = str(artifact_path)
    return candidate


def _write_review_receipt(task_dir: Optional[Path], report: Mapping[str, Any]) -> str:
    from adverge.adversarial import workflow as workflow_mod

    path = workflow_mod._write_reports(
        Path(task_dir).resolve() if task_dir is not None else None, report)
    return path or ""


def _apply_gate_verdict(result: Dict[str, Any], report: Mapping[str, Any],
                        task_dir: Optional[Path],
                        config: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    original_status = result.get("previous_status")
    blocking = _blocking_verdicts(config)
    verdict = str(report.get("verdict") or "").upper()
    blockers = [
        row for row in (result.get("blockers") or [])
        if not (isinstance(row, Mapping)
                and str(row.get("code") or "").startswith("ADVERSARIAL_REVIEW_"))
    ]
    result["adversarial_review"] = dict(report)
    review_path = _write_review_receipt(task_dir, report)
    if review_path:
        result["adversarial_review"]["artifact_path"] = review_path
    if verdict in blocking:
        result["status"] = "blocked"
        prior = original_status or result.get("previous_status")
        if prior and prior != "blocked":
            result["previous_status"] = prior
        blockers.append({
            "code": "ADVERSARIAL_REVIEW_%s" % verdict,
            "detail": "automatic adversarial review returned %s for the delivered artifact"
                      % verdict,
            "verdict": verdict,
            "review_path": review_path,
        })
        result["blockers"] = blockers
        result["adversarial_review_blocked"] = True
        return result
    if original_status:
        result["status"] = original_status
    result.pop("previous_status", None)
    result.pop("adversarial_review_blocked", None)
    if blockers:
        result["blockers"] = blockers
    else:
        result.pop("blockers", None)
    return result


def _unavailable(result: Dict[str, Any], reason: str,
                 initial_report: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    out = dict(result)
    routed = _route_report(initial_report) if isinstance(initial_report, Mapping) else {}
    out["gate_repair"] = {
        "schema": SCHEMA,
        "status": "unavailable",
        "reason": reason,
        "tickets": len(routed.get("tickets") or []),
        "escalations": sum(1 for row in (routed.get("tickets") or [])
                           if row.get("stage") == "escalate"),
    }
    return out


def repair_after_workflow_gate(
    task_id: str,
    task_description: str,
    result: Any,
    *,
    config: Optional[Mapping[str, Any]] = None,
    session_config: Optional[Mapping[str, Any]] = None,
    task_dir: Optional[Path] = None,
) -> Any:
    """Automatically route a blocked workflow gate into the owning stage."""
    if not isinstance(result, dict):
        return result
    report = result.get("adversarial_review")
    if not isinstance(report, Mapping) or not result.get("adversarial_review_blocked"):
        return result
    run_mode = str(result.get("mode")
                   or (session_config or {}).get("mode") or "")
    if run_mode in ("swarm_sequential", "swarm_tasktree"):
        out = dict(result)
        out["gate_repair"] = {"schema": SCHEMA, "status": "skipped",
                              "reason": "chain_mode_owns_artifact"}
        return out
    try:
        from .strategy_lead import append_mailbox

        append_mailbox(
            task_dir, "pipeline_coordinator", "strategy_publication",
            "gate_blocked", "Workflow gate blocked; routing to owning stage",
            data={"verdict": str(report.get("verdict") or "")})
    except Exception:  # noqa: BLE001 - mailbox is bookkeeping
        pass
    enabled, max_rounds, reason = _repair_settings(config, session_config)
    if not enabled:
        out = dict(result)
        out["gate_repair"] = {"schema": SCHEMA, "status": "skipped", "reason": reason}
        return out

    context, unavailable_reason = _stage_context(
        result, task_dir, task_id, task_description, config, session_config)
    if context is None:
        return _unavailable(dict(result), unavailable_reason, report)

    owner = _owner()
    stage = str(owner.OWNING_STAGE)
    base_task_dir: Path = context["task_dir"]
    artifact_path: Path = context["artifact_path"]
    initial_text: str = context["initial_text"]
    snapshot = _snapshot_files([artifact_path])
    initial_eval = _evaluation_from_report(report)
    evaluated: Dict[str, Dict[str, Any]] = {
        _artifact_sha(initial_text): {
            "report": dict(report),
            "evaluation": initial_eval,
            "text": initial_text,
        }
    }
    runtime: Dict[str, Any] = {"artifact_text": initial_text}

    def assemble(state: Mapping[str, Any]) -> str:
        text = str(state.get(stage) or "")
        _write_text_atomic(artifact_path, text)
        runtime["artifact_text"] = text
        return text

    def evaluate(artifact_md: str) -> Dict[str, Any]:
        from adverge.adversarial.workflow import apply_workflow_gate

        candidate = _candidate_for_gate(result, artifact_path)
        reviewed = apply_workflow_gate(
            task_id, task_description, candidate, config=config,
            session_config=session_config, task_dir=base_task_dir)
        new_report = reviewed.get("adversarial_review")
        if not isinstance(new_report, Mapping):
            new_report = {
                "verdict": "NEEDS_REVIEW", "blocking_count": 1,
                "violations": [], "gaps": ["workflow gate returned no receipt"],
            }
        evaluation = _evaluation_from_report(new_report)
        sha = _artifact_sha(artifact_md)
        evaluated[sha] = {
            "report": dict(new_report),
            "evaluation": evaluation,
            "text": artifact_md,
        }
        return evaluation

    def validate_stage(stage_name: str, before: Any, after: Any,
                       packet: Mapping[str, Any]) -> Optional[Sequence[str]]:
        if stage_name != stage:
            return ["unexpected stage: %s" % stage_name]
        if not isinstance(after, str) or not after.strip():
            return ["%s stage produced an empty artifact" % stage]
        validator = getattr(owner, "validate_revised", None)
        if callable(validator):
            return list(validator(before, after, packet) or [])
        return []

    def stage_handler(packet: Mapping[str, Any]) -> Dict[str, Any]:
        revised = owner.revise_stage(packet, context)
        if isinstance(revised, Mapping):
            text = revised.get("artifact", revised.get("output", ""))
            meta = {key: value for key, value in revised.items()
                    if key not in ("artifact", "output")}
        else:
            text = revised
            meta = {}
        tickets = packet.get("tickets") or []
        notes = list(meta.pop("notes", []) or [])
        notes.append("re-entered %s stage for %d ticket(s)" % (stage, len(tickets)))
        return {
            "artifact": str(text or ""),
            "mode": meta.pop("mode", getattr(owner, "REPAIR_MODE", "%s_stage_reentry" % stage)),
            "notes": notes,
        }

    repair_result = stage_repair.run_repair_loop(
        task=task_description,
        contract=owner.contract_text(task_description),
        upstream=owner.upstream(task_description, result, base_task_dir),
        stages={stage: initial_text},
        assemble=assemble,
        evaluate=evaluate,
        stage_handlers={stage: stage_handler},
        stage_order=[stage],
        validate_stage=validate_stage,
        max_rounds=max_rounds,
        lineage_id="",
        workdir=base_task_dir,
        initial_evaluation=initial_eval,
    )

    best_revision = int(repair_result.get("best_revision") or 0)
    best_sha = str(repair_result.get("best_sha256") or "")
    best_entry = evaluated.get(best_sha) or evaluated.get(_artifact_sha(initial_text))
    final_report = dict((best_entry or {}).get("report") or report)
    if best_revision == 0:
        _restore_files(snapshot)
    else:
        best_text = str((repair_result.get("stages") or {}).get(stage) or "")
        try:
            _write_text_atomic(artifact_path, best_text)
        except OSError:
            pass
        runtime["artifact_text"] = best_text

    out = dict(result)
    out["final_output"] = str(artifact_path)
    hook = getattr(owner, "after_repair", None)
    if callable(hook):
        try:
            hook(out, artifact_path, str(runtime.get("artifact_text") or ""))
        except Exception:  # noqa: BLE001 - a result update must not lose the repair
            pass
    out = _apply_gate_verdict(out, final_report, base_task_dir, config)
    revisions = list(repair_result.get("revisions") or [])
    changed_stages: List[str] = []
    for row in revisions:
        for name in row.get("changed_stages") or []:
            if name not in changed_stages:
                changed_stages.append(name)
    repair_ledger = repair_result.get("claim_ledger")
    repair_ledger = repair_ledger if isinstance(repair_ledger, Mapping) else {}
    repair_claims = [row for row in (repair_ledger.get("claims") or [])
                     if isinstance(row, Mapping)]
    final_claim_status = str((repair_claims[-1] if repair_claims else {}).get("status") or "")
    out["gate_repair"] = {
        "schema": SCHEMA,
        "status": repair_result.get("status"),
        "stage": stage,
        "lineage_id": repair_result.get("lineage_id"),
        "best_revision": best_revision,
        "revision_count": len(revisions),
        "changed_stages": changed_stages,
        "verdict": final_report.get("verdict"),
        "blocking_count": final_report.get("blocking_count"),
        "initial_verdict": report.get("verdict"),
        "initial_blocking_count": report.get("blocking_count"),
        "max_rounds": max_rounds,
        "lineage_path": str(base_task_dir / "repair_lineage.json"),
        "unresolved_tickets": len(repair_result.get("unresolved_tickets") or []),
        "limits": list(repair_result.get("limits") or []),
        "spec_gaps": list(repair_result.get("spec_gaps") or []),
        "claim_status": final_claim_status,
        "retraction_count": len(repair_ledger.get("retractions") or []),
    }
    return out
