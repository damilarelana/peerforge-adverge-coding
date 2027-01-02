"""Orchestrator — the single entry point for every task (Part 8).

Canonical package form (Part 5.y collision 1): ``adverge/orchestrator/`` with
``__init__`` re-exporting ``MODES``, ``run_pipeline``/``run_task``, and the RSI
entry so every ``from adverge.orchestrator import ...`` site resolves.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

from adverge import events
from adverge.config_loader import load_global_config, validate_config
from adverge.convergence import gate_pass
from adverge.ledger import write_ledger_entry
from adverge.lib import infer_domain
from adverge.modes.aliases import normalize_mode
from adverge.modes.registry import refusal_for
from adverge.orchestration import capabilities as capabilities_layer
from adverge.runner import mode_handoff
from adverge.modes import (swarm_batch, swarm_convergence, swarm_sequential,
                           swarm_verifier, swarm_sidekick, swarm_solo, swarm_relay,
                           swarm_reviewer, swarm_rsi, swarm_system, swarm_phased,
                           swarm_tasktree)
from adverge.subsystems.cost_tracker import CostTracker
from adverge.subsystems.execugraph import ExecuGraph
from adverge.subsystems.readiness_gate import validate_readiness

MODES = {
    "swarm_solo": swarm_solo.run,
    "swarm_relay": swarm_relay.run,
    "swarm_convergence": swarm_convergence.run,
    "swarm_sidekick": swarm_sidekick.run,
    "swarm_verifier": swarm_verifier.run,
    "swarm_reviewer": swarm_reviewer.run,
    "swarm_batch": swarm_batch.run,
    "swarm_rsi": swarm_rsi.run,
    "swarm_system": swarm_system.run,
    "swarm_sequential": swarm_sequential.run,
    # The AMS phased structure is a dedicated runner, not a phase plan: it
    # composes whole isolated coding passes (explore / prove / judge).
    "swarm_phased": swarm_phased.run,
    # The selectable lead/helper task-tree AC mode (shared five-table
    # coordination, bounded split/claim/land roll-up and lead synthesis).
    "swarm_tasktree": swarm_tasktree.run,
}

__all__ = ["MODES", "run_pipeline", "run_task", "validate_pool", "load_task",
           "RSI_LEGACY_ENTRY", "FORBIDDEN_AGENTS", "RunCancelled"]


class RunCancelled(BaseException):
    """The operator cancelled this run; raised between stages.

    Derived from ``BaseException`` on purpose. The pipeline wraps most of its
    stage bodies in ``except Exception`` so that one failing subsystem cannot
    take down a run; those handlers would also swallow a cancellation and carry
    on drafting, which is the exact behaviour a stop control exists to prevent.
    The queue catches this class explicitly.
    """


def _transition(task_dir: Path):
    """Announce a stage transition, then stop the run if it was cancelled.

    The graph is the only thing that knows where a run is, so its transition
    callback is the only honest place to check. A cancelled run therefore
    finishes the stage it is in and stops at the next boundary — the partial
    artefacts stay on disk, and the row says `cancelled` rather than pretending
    the run never happened.
    """
    def announce(payload: Dict[str, Any]) -> None:
        # `emit(task_dir, event_type, **fields)` — the payload arrives with its
        # own `type`, which is the event name, not a field. Passing it straight
        # through used to raise TypeError inside a handler that swallows
        # exceptions, so every stage transition was silently dropped from the
        # event ledger. Recording it properly is what makes `step` readable.
        fields = {key: value for key, value in payload.items() if key != "type"}
        events.emit(task_dir, str(payload.get("type") or "node_transition"), **fields)
        marker = task_dir / "cancel.requested"
        if marker.exists():
            events.emit(task_dir, "run_cancelled",
                        node=payload.get("node"),
                        status=payload.get("status"))
            raise RunCancelled(
                "cancelled by the operator at the stage boundary after %s"
                % (payload.get("node") or "the previous stage"))
    return announce

# AGENT-PURGE (E-PURGE-582). The four identifiers are permanently removed; the
# spec redacts them, so the stable placeholders below are the match strings a
# configuration must never carry. Case-insensitive exact match on id/harness.
FORBIDDEN_AGENTS = frozenset({
    "[banned-agent-removed-01 — e-purge-582 / guc-banned-01]",
    "[banned-agent-removed-01 — e-purge-582 / guc-banned-01]code",
    "[banned-agent-removed-02 — e-purge-582 / guc-banned-01]",
    "[banned-agent-removed-03 — e-purge-582 / guc-banned-01]",
    "[banned-agent-removed-04 — e-purge-582 / guc-banned-01]",
})

# Legacy alias kept for /api/v3/rsi and the CLI (Parts 13, 50.6).
RSI_LEGACY_ENTRY = swarm_rsi.run


class PoolError(ValueError):
    """A configuration names a removed agent or has no complete model route."""

    code = "E-PURGE-582"


def validate_pool(config: Mapping[str, Any]) -> None:
    """Reject removed agents and incomplete model routes before any spawn."""
    from adverge.harnesses.roster import (ACTIVE_HARNESSES, is_active,
                                         is_retired)
    from adverge.routing import ac_routing

    for agent in config.get("agents", []):
        ident = str(agent.get("id", "")).strip().lower()
        harness = str(agent.get("harness", "")).strip().lower()
        for name in FORBIDDEN_AGENTS:
            if ident == name or harness == name:
                raise PoolError(
                    "AGENT-PURGE violation: %r is permanently removed (E-PURGE-582)"
                    % agent.get("id"))
        for name in (ident, harness):
            if is_retired(name):
                raise PoolError(
                    "AGENT-PURGE violation: harness %r was retired by the operator "
                    "and cannot be scheduled (E-PURGE-583)" % agent.get("id"))
            if name and not is_active(name):
                raise PoolError(
                    "harness %r is not on the active roster: %s"
                    % (agent.get("id"), ", ".join(ACTIVE_HARNESSES)))
        route = ac_routing.validate_agent_route(agent, config)
        if not route.get("ok"):
            raise PoolError(str(route.get("detail") or "route_unavailable"))


def load_task(task_id: str, base_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Read a task's persisted inputs; a missing task is a hard error."""
    from adverge.state_paths import tasks_dir

    task_dir = Path(base_dir) if base_dir is not None else tasks_dir("tasks")
    task_dir = task_dir / task_id
    task_md = task_dir / "task.md"
    if not task_md.exists():
        raise FileNotFoundError("task not found: %s" % task_id)
    session = {}
    session_path = task_dir / "session_config.json"
    if session_path.exists():
        session = json.loads(session_path.read_text(encoding="utf-8"))
    return {"task_id": task_id,
            "task_description": task_md.read_text(encoding="utf-8"),
            "session_config": session, "task_dir": task_dir}



def prepare_task_kind(task_description: str, config: Mapping[str, Any],
                      task_dir: Path):
    """The deterministic preflight, once per run, before any mode dispatches.

    Returns ``(advisory, refusal)``. The advisory carries the task kind and the
    route; it is written to ``task_kind.json`` even when empty. A refusal exists
    only when the config sets ``task_kind.preflight: "refuse"`` and the prompt is
    outside the declared domain. The default is advisory, so an existing
    accepted run is not refused by this call.

    This is the one place every mode passes through, which is why the record is
    mode-independent: there is no per-mode branch to forget.
    """
    advisory: Dict[str, Any] = {}
    try:
        from adverge.phases import task_kind
        advisory = task_kind.preflight(task_description, config)
    except Exception:  # noqa: BLE001 - a record is not a gate
        return {}, None
    try:
        (task_dir / "task_kind.json").write_text(
            json.dumps(advisory, indent=2, sort_keys=True), encoding="utf-8")
    except OSError:
        pass
    refusal = None
    if advisory.get("task_kind_refuse"):
        refusal = {"code": "TASK_KIND_REFUSED",
                   "detail": advisory.get("task_kind_reason")
                             or "the task is outside this product's declared domain"}
    return advisory, refusal


def record_task_kind(result: Any, advisory: Mapping[str, Any]) -> Any:
    """Merge the advisory into the run result without changing its shape."""
    if not advisory:
        return result
    try:
        from adverge.phases import task_kind
        return task_kind.record(result, dict(advisory))
    except Exception:  # noqa: BLE001 - a record must not fail a completed run
        return result


def run_pipeline(task_id: str, task_description: str,
                 session_config: Optional[Dict[str, Any]] = None,
                 config: Optional[Dict[str, Any]] = None,
                 base_dir: Optional[Path] = None) -> Dict[str, Any]:
    # PART 486: the task text is prompt context too. Strip inline payloads and
    # credential shapes once at ingress so a pasted-data key is neither stored in
    # the record nor re-sent to every phase of every round.
    try:
        from adverge.runner import context_plan as _context_plan

        task_description, _task_facts = _context_plan.prepare_prompt(task_description)
    except Exception:  # noqa: BLE001 - a scrub must never refuse a run
        pass
    # A design task (carousel/flyer, website/landing/portfolio) carries the
    # local design kit's rules and finish checklist into every mode's prompt.
    # Non-design tasks are byte-identical to before.
    try:
        from adverge.design_kit import apply_to_task as _apply_design

        task_description = _apply_design(task_description)
    except Exception:  # noqa: BLE001 - routing is additive, never a gate
        pass
    """The absolute entry point. Sequential and deterministic."""
    # An explicit base wins; otherwise the installed service's state root, and
    # only a bare checkout falls back beside the application. A relative base is
    # application-relative, never the checkout root.
    from adverge.state_paths import tasks_dir

    app = Path(__file__).resolve().parents[2]
    base = Path(base_dir) if base_dir is not None else tasks_dir(app / "tasks")
    if not base.is_absolute():
        base = app / base
    task_dir = base / task_id
    task_dir.mkdir(parents=True, exist_ok=True)
    (task_dir / "task.md").write_text(task_description or "", encoding="utf-8")

    if config is None:
        config = load_global_config()
    try:
        validate_config(config)
        validate_pool(config)
    except (PoolError, ValueError) as exc:
        events.emit(task_dir, "run_rejected", error=str(exc))
        return {"task_id": task_id, "status": "error",
                "code": getattr(exc, "code", "CONFIG_INVALID"),
                "error": str(exc)}
    session_config = dict(session_config or {})
    mode = normalize_mode(session_config.get("mode") or config.get("mode")
                          or "swarm_convergence")
    refusal = refusal_for(mode)
    if refusal:
        error = "Invalid mode: %s. %s" % (mode, refusal["error"])
        events.emit(task_dir, "run_rejected", error=error,
                    mode=mode, code=refusal["code"])
        return {"task_id": task_id, "status": "error", **refusal, "error": error}
    session_config["mode"] = mode
    # W1: Batch/RSI/System left the AC selector. A run that still names the
    # legacy mode id keeps running for one compatibility window and is
    # recorded as a capability use with a deprecation record, so the entry
    # point cannot disappear before the integral layer exists.
    capability = capabilities_layer.capability_for_mode(mode)
    if capability:
        session_config.setdefault("capability", capability)
        events.emit(task_dir, "capability_mode_legacy",
                    **capabilities_layer.deprecation(mode))
    (task_dir / "session_config.json").write_text(
        json.dumps(session_config, indent=2, sort_keys=True), encoding="utf-8")

    # W4 continuation: every AC mode gets a resumable mode-level handoff.
    _handoff, mode_task_description = mode_handoff.prepare(
        task_dir, task_id=task_id, mode=mode, task_description=task_description,
        resume=bool(session_config.get("resume_from_handoff")))

    # Review/decision inbox boundary: an open review item blocks this run until
    # a human decides it; a recorded decision is consumed once here (handoff
    # evidence + bounded prompt prefix) and cannot be applied twice. A corrupt
    # queue refuses rather than silently pretending there is no pending item.
    try:
        from adverge.review import review_queue as _review_queue
        _review = _review_queue.apply_decisions(task_dir)
    except Exception as exc:  # noqa: BLE001 - fail closed on unreadable review state
        blocker = {"code": "REVIEW_QUEUE_UNREADABLE",
                   "detail": "review queue could not be read: %s" % exc}
        events.emit(task_dir, "run_blocked", blockers=[blocker], code=blocker["code"])
        mode_handoff.finish(task_dir, status="blocked",
                            pending=["repair tasks/%s/review_queue.json and retry" % task_id],
                            error=blocker["code"])
        return {"task_id": task_id, "status": "blocked", "blockers": [blocker],
                "mode": mode}
    if _review.get("pending"):
        pending_ids = [str(row.get("id") or "") for row in _review["pending"]]
        blocker = {"code": "REVIEW_PENDING",
                   "detail": "review item(s) pending decision: " + ", ".join(pending_ids),
                   "item_ids": pending_ids}
        events.emit(task_dir, "run_blocked", blockers=[blocker],
                    code=blocker["code"])
        mode_handoff.finish(
            task_dir, status="blocked",
            pending=["decide review item %s" % ident for ident in pending_ids],
            error=blocker["code"])
        return {"task_id": task_id, "status": "blocked", "blockers": [blocker],
                "mode": mode}
    if _review.get("applied"):
        evidence = [
            "review:%s:%s" % (row.get("id"), row.get("status"))
            for row in _review["applied"]
        ]
        mode_handoff.record_phase(task_dir, phase="review", status="applied",
                                  evidence=evidence)
        mode_task_description = (
            _review_queue.resume_prefix(_review["applied"]) + mode_task_description)
        events.emit(task_dir, "review_applied",
                    items=[row.get("id") for row in _review["applied"]])

    try:
        from adverge.observability.config_receipt import (build, from_mapping,
                                                          write)
        from adverge.config_loader import config_path as _config_path
        source = _config_path()
        receipt = (build(source) if source.exists()
                   else from_mapping(config, source=str(source)))
        write(receipt, task_dir / "config_receipt.json")
        config_receipt_hash = receipt["config_sha256"]
    except Exception as exc:  # a missing receipt is reported, never invented
        events.emit(task_dir, "config_receipt_failed", error=str(exc))
        config_receipt_hash = None

    mode = session_config["mode"]
    graph = ExecuGraph(task_id, task_dir,
                       on_transition=_transition(task_dir))
    graph.add_node("START", "meta", [], {"mode": mode})
    graph.update_node("START", "completed", {"mode": mode})

    graph.add_node("INGESTION", "phase", ["START"])
    graph.update_node("INGESTION", "active")
    events.emit(task_dir, "ingestion_started", task_id=task_id, mode=mode)

    category = infer_domain(task_description)
    (task_dir / "category.txt").write_text(category + "\n", encoding="utf-8")

    exit_conditions = {
        "exit_conditions": [
            {"type": "convergence", "require_all_pass": True, "max_rounds": 3},
            {"type": "budget_stopped",
             "max_cost_usd": float(config.get("meta", {}).get(
                 "max_cost_per_run", 3.00))},
        ]
    }
    (task_dir / "exit_conditions.yaml").write_text(
        _yaml_dump(exit_conditions), encoding="utf-8")

    try:
        from adverge.knowledge.retrieval_gate import should_retrieve
        from adverge.memory.memory_sanitizer import sanitise_context
        from adverge.subsystems.selective_memory_loader import SelectiveMemoryLoader

        retrieve, _query = should_retrieve(task_description, config)
        if retrieve:
            raw_memory = SelectiveMemoryLoader().load_for_task(
                task_description, category=category)
            clean_memory = sanitise_context(raw_memory, config)
            (task_dir / "memory_context.txt").write_text(clean_memory,
                                                         encoding="utf-8")
            events.emit(task_dir, "memory_loaded", chars=len(clean_memory),
                        category=category)
    except Exception as exc:
        events.emit(task_dir, "memory_load_failed", error=str(exc))

    try:
        from adverge.subsystems.complexity_router import suggest_mode, write_suggestion
        suggestion = suggest_mode(task_description, config)
        if suggestion.get("enabled"):
            write_suggestion(task_dir, suggestion)
            events.emit(task_dir, "complexity_suggestion", **suggestion)
    except Exception:
        suggestion = {"enabled": False}

    ready, blockers = validate_readiness(task_id, config, task_dir)
    graph.update_node("INGESTION", "completed", {"category": category})
    if not ready:
        _finish_failed(graph, task_dir, "run_blocked", blockers=blockers)
        mode_handoff.finish(task_dir, status="blocked",
                            pending=["resolve the blocker and retry"],
                            error="run_blocked")
        return {"task_id": task_id, "status": "blocked", "blockers": blockers,
                "mode": mode}

    # Part 363: apply the operator's routes after readiness has judged the
    # configured pool. A disabled harness leaves the pool; a mapped provider
    # replaces the agent's base URL, model, protocol, and key reference. The
    # config file itself is never rewritten.
    try:
        from adverge.routing.provider_store import apply_routing
        config = apply_routing(config)
    except Exception as exc:
        _finish_failed(graph, task_dir, "run_blocked",
                       blockers=[{"code": "ROUTE_UNREADABLE", "detail": str(exc)}])
        mode_handoff.finish(task_dir, status="blocked",
                            pending=["fix the provider route and retry"],
                            error=str(exc))
        return {"task_id": task_id, "status": "blocked",
                "blockers": [{"code": "ROUTE_UNREADABLE", "detail": str(exc)}],
                "mode": mode}
    if not config.get("agents"):
        blockers = [{"code": "NO_ACTIVE_AGENTS",
                     "detail": "every harness is disabled by its route"}]
        _finish_failed(graph, task_dir, "run_blocked", blockers=blockers)
        mode_handoff.finish(task_dir, status="blocked",
                            pending=["enable at least one harness and retry"],
                            error="NO_ACTIVE_AGENTS")
        return {"task_id": task_id, "status": "blocked", "blockers": blockers,
                "mode": mode}

    # Prompt understanding, once per run and before any mode dispatches: the
    # subject and intent the models read, plus the deterministic floor. Advisory;
    # a classifier outage never refuses the run.
    understanding: Dict[str, Any] = {}
    try:
        from adverge.phases import query_understanding as _understanding
        understanding = _understanding.understand(
            task_description, config, session_config=session_config)
    except Exception:  # noqa: BLE001 - understanding is evidence, not a gate
        understanding = {}
    session_config["query_understanding"] = understanding
    try:
        (task_dir / "query_understanding.json").write_text(
            json.dumps(understanding, indent=2, sort_keys=True), encoding="utf-8")
    except OSError:
        pass

    # The deterministic task-kind preflight, once per run and before any mode
    # dispatches. It also computes the route. Advisory by default; a config that
    # sets `task_kind.preflight: "refuse"` is the only path that blocks here.
    task_advisory, task_refusal = prepare_task_kind(task_description, config, task_dir)
    session_config["task_kind"] = task_advisory

    task_plan_record = {}
    try:
        from adverge import task_plan as _task_plan
        task_plan_record = _task_plan.build(
            task_description, task_advisory.get("route") or {}, understanding, mode)
        _task_plan.write(task_plan_record, task_dir)
        session_config["task_plan"] = task_plan_record
    except Exception:  # noqa: BLE001 - a plan record must not block a run
        task_plan_record = {}

    if task_refusal is not None:
        _finish_failed(graph, task_dir, "run_blocked", blockers=[task_refusal])
        mode_handoff.finish(task_dir, status="blocked",
                            pending=["rephrase the task for this product or set "
                                     "task_kind.preflight=advisory"],
                            error="TASK_KIND_REFUSED")
        return {"task_id": task_id, "status": "blocked",
                "blockers": [task_refusal], "mode": mode,
                "task_kind": task_advisory.get("task_kind") or {},
                "task_route": task_advisory.get("route") or {},
                "task_plan": task_plan_record}

    cap = float(config.get("meta", {}).get("max_cost_per_run", 3.00))
    cost_tracker = CostTracker(task_id, task_dir, cap_usd=cap)
    try:
        from adverge.pipeline.strategy_lead import open_strategy_charter

        open_strategy_charter(
            task_id, task_description, config=config,
            session_config=session_config, task_dir=task_dir)
    except Exception:  # noqa: BLE001 - charter bookkeeping must not block a run
        pass
    events.emit(task_dir, "run_started", task_id=task_id, mode=mode,
                category=category, agents=[a.get("id") for a in config.get("agents", [])])

    try:
        result = MODES[mode](task_id, mode_task_description, config, session_config,
                             graph, cost_tracker, base=base, task_dir=task_dir)
    except Exception as exc:  # a mode crash is a failed run, not a lost daemon
        result = {"task_id": task_id, "mode": mode, "status": "failed",
                  "error": "%s: %s" % (type(exc).__name__, exc)}
        events.emit(task_dir, "run_failed", error=str(exc))
        _finish_failed(graph, task_dir, "run_failed", error=str(exc))

    result = record_task_kind(result, task_advisory)
    result.setdefault("query_understanding", understanding)
    try:
        from adverge import task_plan as _task_plan
        _task_plan.attach(task_plan_record, result, task_dir)
    except Exception:  # noqa: BLE001 - the run is complete without a plan record
        pass
    try:
        from adverge.adversarial.workflow import apply_workflow_gate
        result = apply_workflow_gate(
            task_id, task_description, result, config=config,
            session_config=session_config, task_dir=task_dir)
    except Exception as exc:  # noqa: BLE001 - fail closed, name the error
        result["adversarial_review"] = {"status": "error", "reason": str(exc)}
        if str(result.get("status")) in ("completed", "winner_selected"):
            result["previous_status"] = result.get("status")
            result["status"] = "blocked"
            result.setdefault("blockers", []).append({
                "code": "ADVERSARIAL_REVIEW_ERROR",
                "detail": "adversarial workflow gate failed: %s" % exc})
    if isinstance(result, dict) and result.get("adversarial_review_blocked"):
        try:
            from adverge.pipeline.gate_repair import repair_after_workflow_gate

            result = repair_after_workflow_gate(
                task_id, task_description, result, config=config,
                session_config=session_config, task_dir=task_dir)
        except Exception as exc:  # noqa: BLE001 - fail closed, keep the block
            result["gate_repair"] = {
                "status": "error",
                "reason": "%s: %s" % (type(exc).__name__, exc),
            }
    if isinstance(result, dict):
        try:
            from adverge.pipeline.strategy_lead import apply_strategy_lead

            result = apply_strategy_lead(
                task_id, result, config=config,
                session_config=session_config, task_dir=task_dir)
        except Exception as exc:  # noqa: BLE001 - fail closed, name the error
            result["strategy_lead"] = {
                "status": "error",
                "reason": "%s: %s" % (type(exc).__name__, exc),
            }
            if str(result.get("status")) in (
                    "completed", "winner_selected", "success", "ok", "done"):
                result["previous_status"] = result.get("status")
                result["status"] = "blocked"
                result.setdefault("blockers", []).append({
                    "code": "STRATEGY_LEAD_ERROR",
                    "detail": "strategy lead failed: %s" % exc,
                })
    mode_handoff.finish_result(task_dir, result)
    result.setdefault("mode_handoff", str(mode_handoff.path_for(task_dir)))
    if capability:
        # The run is a capability use, not an AC choice. The row carries the
        # measured availability and the honest integral state.
        result.setdefault("capability", capabilities_layer.row(capability))

    if result.get("status") in ("completed", "winner_selected"):
        try:
            from adverge.knowledge.extractor import extract_knowledge_hook
            extract_knowledge_hook(task_id, task_dir, config)
        except Exception as exc:
            events.emit(task_dir, "extraction_failed", error=str(exc))

    try:
        from adverge.security.evidence_chain import EvidenceChain
        chain = EvidenceChain(task_dir / "evidence.jsonl")
        chain.append("run_result", {
            "status": result.get("status"), "mode": mode,
            "cost_usd": (result.get("cost") or {}).get("cost_usd", 0.0),
            "winner": result.get("winner"),
            "promoted": result.get("promoted"),
        })
        result["evidence"] = str(chain.path)
        result["evidence_ok"] = chain.verify()["ok"]
    except Exception as exc:
        events.emit(task_dir, "evidence_failed", error=str(exc))

    try:
        _record_membership(task_id, base, config, result)
    except Exception as exc:
        events.emit(task_dir, "membership_failed", error=str(exc))

    final_status = ("completed" if result.get("status") in
                    ("completed", "winner_selected") else "failed")
    # A mode that crashed calls `_finish_failed`, which already created and
    # closed FINAL_OUTPUT. Re-adding it raised `GraphError: node already
    # exists` and replaced the real failure ("name 'Path' is not defined")
    # with a graph error. Finalisation is idempotent: create the node only when
    # the failure path did not, then record the outcome once.
    if graph.node("FINAL_OUTPUT") is None:
        graph.add_node("FINAL_OUTPUT", "meta", ["INGESTION"])
    graph.update_node("FINAL_OUTPUT", final_status,
                      {"status": result.get("status")})
    reported_cost = result.get("cost")
    cost_usd = (reported_cost.get("cost_usd", 0.0)
                if isinstance(reported_cost, Mapping) else 0.0)
    write_ledger_entry("stage", task_id, {
        "event": "run_finished", "status": result.get("status"),
        "mode": mode, "cost_usd": cost_usd})
    events.emit(task_dir, "run_finished", status=result.get("status"),
                mode=mode)
    result.setdefault("task_id", task_id)
    result.setdefault("mode", mode)
    result["category"] = category
    result["execugraph"] = str(graph.path)
    if config_receipt_hash:
        result["config_receipt"] = str(task_dir / "config_receipt.json")
        result["config_sha256"] = config_receipt_hash
    return result


def _record_membership(task_id: str, base: Path, config: Mapping[str, Any],
                       result: Mapping[str, Any]) -> None:
    """Persist the run's members with both health axes (Part 348)."""
    from adverge.membership.store import MembershipStore, member

    config_by_id = {a.get("id"): a for a in config.get("agents", [])}
    verification: Dict[str, Any] = {}
    raw = result.get("verification") or {}
    if isinstance(raw, dict):
        for value in raw.values():
            if isinstance(value, dict):
                for agent_id, payload in value.items():
                    if isinstance(payload, dict):
                        verification[agent_id] = payload
    for stage in result.get("stages", []):
        payload = stage.get("verification") if isinstance(stage, dict) else None
        if isinstance(payload, dict):
            for agent_id, row in payload.items():
                if isinstance(row, dict):
                    verification[agent_id] = row
    agents = list(verification) or [str(a) for a in
                                    (result.get("agents") or [])]
    members = []
    for agent_id in agents:
        record = config_by_id.get(agent_id, {})
        row = verification.get(agent_id, {})
        members.append(member(
            agent_id,
            harness=str(record.get("harness", "")),
            provider=str(record.get("_route_id")
                         or record.get("provider_id") or ""),
            model=str(record.get("api_backend", "")),
            verified=(gate_pass(row, config)) if row else None,
            responded=bool(row) or result.get("status") in ("completed", "winner_selected"),
        ))
    if members:
        MembershipStore(base).write(task_id, members)


def _finish_failed(graph: ExecuGraph, task_dir: Path, event: str, **detail: Any) -> None:
    """Close the graph without mutating START (GRAPH-2: terminal is immutable)."""
    if graph.node("FINAL_OUTPUT") is None:
        graph.add_node("FINAL_OUTPUT", "meta", ["INGESTION"])
    try:
        graph.update_node("FINAL_OUTPUT", "failed", dict(detail))
    except Exception:
        pass
    events.emit(task_dir, event, **detail)


def _yaml_dump(payload: Mapping[str, Any]) -> str:
    try:
        import yaml
        return yaml.safe_dump(dict(payload), sort_keys=False)
    except Exception:
        return json.dumps(payload, indent=2)


# Backwards-compatible name used by the service layer and every mode runner.
run_task = run_pipeline