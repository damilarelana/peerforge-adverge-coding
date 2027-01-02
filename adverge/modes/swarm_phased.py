"""Mode: swarm_phased — the AMS phased structure as an opt-in AC mode.

The integral layer is :class:`adverge.orchestration.phases.PhaseRunner`; this
module supplies the coding-repo pipeline for one phase agent and keeps the
mode's result shape. One phase agent is a normal isolated coding pass (the
`run_stage` pipeline from :mod:`adverge.modes._common`: one agent, one round, no
cross-critique), so the phased structure composes passes the product already
knows how to make and does not add a second pipeline.

Cost is deliberately explicit: ``explorers + team*rounds + 1 + 1`` coding
passes per attempt, and a rejected attempt repeats that with the ruled-out
directions. The mode is opt-in; the everyday default is unchanged.

Isolation is structural, not a convention: every phase call gets its own task
directory and its own ``InvocationScope`` (created by the PhaseRunner), and the
sub-pass runs with ``graph=None`` so concurrent isolated passes can never
interleave writes into the run's ExecuGraph. The phased report under
``phases/report.json`` is the record of those calls; the run's own graph still
gets its START/INGESTION/FINAL_OUTPUT from the dispatcher.
"""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path

from adverge.state_paths import tasks_dir
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

from adverge.budget.limits import RunBudget
from adverge.modes._common import run_stage, write_final
from adverge.modes.pool import pool_ids
from adverge.orchestration.task_coordination import TaskTreeRun
from adverge.orchestration.runtime import ActivityRegistry, snapshot_from
from adverge.orchestration.patterns import (
    PatternRunner,
    classify_work,
    pattern as resolve_pattern,
)
from adverge.orchestration.phases import (
    DEFAULT_EXPLORERS,
    DEFAULT_MAX_RETRIES,
    DEFAULT_ROUNDS,
    DEFAULT_TEAM,
    DEFAULT_WORKERS,
    PhaseRunner,
)
from adverge.stage_modes import MODES as STAGE_MODES

#: The AC mode one phase agent runs under. Frozen to solo so a phased attempt
#: costs what the phase plan says rather than multiplying hidden sub-modes.
DEFAULT_AGENT_MODE = "swarm_solo"

#: The structure label the result and the phase report carry.
STRUCTURE = "explore-apart/prove-together/judge-independently"


def _mode_config(config: Mapping[str, Any]) -> Dict[str, Any]:
    modes = (config or {}).get("modes")
    block = modes.get("swarm_phased") if isinstance(modes, dict) else None
    return dict(block) if isinstance(block, dict) else {}


def _save_result(task_dir: Path, result: Mapping[str, Any]) -> None:
    """Persist the run record beside the mode's own artifacts.

    Every AC mode writes ``result.json`` so run status, Swarm Activity, the
    Live Swarm Map fallback and the TUI lanes read the same record when the
    operator changes swarm mode. Failure to write is bookkeeping only; the
    mode's returned result stays authoritative.
    """
    try:
        task_dir.mkdir(parents=True, exist_ok=True)
        path = task_dir / "result.json"
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(dict(result), indent=2, sort_keys=True,
                                  default=str) + "\n", encoding="utf-8")
        tmp.replace(path)
    except OSError:
        pass


def _int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return int(default)


def _roster(config: Mapping[str, Any], session: Mapping[str, Any]) -> List[str]:
    """The mode's pool, narrowed by an explicit session roster.

    A phase agent gets exactly one of these, so the phased run never expands a
    phase into a hidden panel: one pass, one agent, as the plan says.
    """
    pool = pool_ids(config, "swarm_phased")
    requested = [str(a) for a in (session.get("agents") or []) if a in pool]
    return requested or pool


def _agent_for(role: str, roster: List[str]) -> Optional[str]:
    """Deterministic role -> agent mapping; a roster shorter than the team cycles.

    The judge is the last roster entry and the synthesizer the first, so a pool
    of at least three never gives the judge the team's chair by accident.
    """
    if not roster:
        return None
    match = re.search(r"-(\d+)$", str(role))
    if match:
        index = int(match.group(1)) - 1
    elif str(role) == "judge":
        index = len(roster) - 1
    else:
        index = 0
    return roster[index % len(roster)]


def _last_diversity(summary: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    """The most recent measured agreement row, or ``None`` before an attempt."""
    for row in reversed(list(summary.get("attempt_rows") or [])):
        if isinstance(row, Mapping) and isinstance(row.get("diversity"), dict):
            return dict(row["diversity"])
    return None


def run_swarm_phased(task_id: str, task_description: str,
                     config: Mapping[str, Any],
                     session_config: Optional[Mapping[str, Any]] = None,
                     graph=None, cost_tracker=None,
                     *, base: Optional[Path] = None,
                     task_dir: Optional[Path] = None,
                     run_stage_fn: Optional[Callable[..., Dict[str, Any]]] = None,
                     judge_fn: Optional[Callable[..., Dict[str, Any]]] = None,
                     **kwargs: Any) -> Dict[str, Any]:
    """Run the AMS structure: explore apart, prove together, judge independently.

    ``run_stage_fn`` is the seam the tests use to replace the coding pipeline;
    it has the exact signature of :func:`adverge.modes._common.run_stage`.
    """
    config = dict(config or {})
    session = dict(session_config or {})
    mode_cfg = _mode_config(config)
    task_dir = Path(task_dir) if task_dir else tasks_dir() / task_id
    task_dir.mkdir(parents=True, exist_ok=True)
    runner = run_stage_fn or run_stage
    roster = _roster(config, session)
    coordination = TaskTreeRun.for_run(
        config=config, session=session, task_id=str(task_id),
        task_dir=task_dir, goal=str(task_description or ""),
        lead=str(session.get("coordination_lead") or mode_cfg.get("lead")
                 or "phased-lead"),
        default_enabled=True)
    wall = session.get("max_wall_seconds", mode_cfg.get("max_wall_seconds"))
    if wall is None:
        wall = mode_cfg.get("max_wall_minutes")
        wall = (float(wall) * 60.0) if wall is not None else None
    calls_ceiling = session.get("max_agent_calls",
                                mode_cfg.get("max_agent_calls",
                                             mode_cfg.get("max_calls")))
    try:
        budget = RunBudget(max_wall_seconds=wall,
                           max_agent_calls=calls_ceiling)
    except ValueError:
        budget = RunBudget()
    reminders: List[Dict[str, Any]] = []

    agent_mode = str(session.get("phased_agent_mode")
                     or mode_cfg.get("agent_mode") or DEFAULT_AGENT_MODE)
    if agent_mode not in STAGE_MODES:
        agent_mode = DEFAULT_AGENT_MODE
    explorers = _int(session.get("phased_explorers", mode_cfg.get("explorers")),
                     DEFAULT_EXPLORERS)
    team = _int(session.get("phased_team", mode_cfg.get("team")), DEFAULT_TEAM)
    rounds = _int(session.get("phased_rounds", mode_cfg.get("rounds")), DEFAULT_ROUNDS)
    retries = _int(session.get("phased_max_retries", mode_cfg.get("max_retries")),
                   DEFAULT_MAX_RETRIES)
    workers = _int(session.get("phased_workers", mode_cfg.get("workers")),
                   DEFAULT_WORKERS)
    # Work-kind detection: recorded always; it selects the structure only when
    # the operator asked for `pattern: auto` (the default pattern is `general`).
    work = classify_work(
        task_description,
        hints={"work_kind": session.get("work_kind"),
               "task_kind": session.get("task_kind")
                            or config.get("task_kind")})
    requested_pattern = str(session.get("pattern")
                            or mode_cfg.get("pattern") or "general")
    auto_pattern = bool(session.get("auto_pattern",
                                    mode_cfg.get("auto_pattern", False)))
    if requested_pattern == "auto" or auto_pattern:
        chosen_pattern = str(work["pattern"])
    else:
        chosen_pattern = str(resolve_pattern(requested_pattern).id)

    stages: List[Dict[str, Any]] = []
    stages_lock = threading.Lock()

    def budgeted(agent_name: str, kind: str, prompt: str
                 ) -> Tuple[bool, str, str]:
        """Check the run budget, append one time-remaining reminder once."""
        if budget.armed and budget.check():
            return False, "budget:%s" % budget.reason, prompt
        if budget.armed:
            reminder = budget.take_reminder()
            if reminder:
                prompt = prompt + "\n\nTIME REMAINING\n" + reminder["text"]
                reminders.append({
                    "agent": str(agent_name), "kind": kind,
                    "threshold": reminder["threshold"],
                    "remaining_s": reminder["remaining_s"],
                    "fraction_used": reminder["fraction_used"],
                })
                coordination.remind(elapsed_s=budget.elapsed(),
                                    budget_s=budget.max_wall_seconds)
            budget.charge()
        return True, "", prompt

    def run_agent(role: str, prompt: str, meta: Mapping[str, Any],
                  scope) -> Dict[str, Any]:
        """One isolated coding pass for one phase role."""
        phase = str(meta.get("phase") or "")
        attempt = _int(meta.get("attempt"), 1)
        round_index = _int(meta.get("round"), 0)
        allowed, budget_error, prompt = budgeted(role, "phase", prompt)
        if not allowed:
            return {"text": "", "error": budget_error,
                    "knowledge": "%s/%s" % (phase, role)}
        sub_id = "%s_phased_%02d_%s_%s%s" % (
            task_id, attempt, phase,
            (("r%02d_" % round_index) if round_index else ""), role)
        call_dir = Path(getattr(scope, "root", None)
                        or (task_dir / "phases"))
        agent = _agent_for(role, roster)
        sub_session = dict(session)
        sub_session["mode"] = agent_mode
        stage = runner(sub_id, prompt, 0, config, sub_session, None,
                       cost_tracker, base=base, task_dir=call_dir,
                       agents=[agent] if agent else None, rounds=1,
                       do_critique=False) or {}
        record = dict(stage)
        record.update({"phased_role": role, "phased_phase": phase,
                       "phased_attempt": attempt, "phased_round": round_index,
                       "phased_agent": agent})
        with stages_lock:
            stages.append(record)
        text = str(stage.get("output") or "")
        if text.strip():
            artifact = call_dir / "response.md"
            try:
                artifact.parent.mkdir(parents=True, exist_ok=True)
                artifact.write_text(text, encoding="utf-8")
            except OSError as exc:  # the text still travels with the call
                return {"text": text, "error": "artifact unwritable: %s" % exc,
                        "knowledge": "%s/%s" % (phase, role)}
            return {"artifact": str(artifact), "text": text,
                    "knowledge": "%s/%s" % (phase, role)}
        failure = str(stage.get("error") or "")
        detail = str(stage.get("detail") or "")
        generation_errors = list(stage.get("generation_errors") or [])
        if not generation_errors:
            record_path = call_dir / "generation_errors.json"
            try:
                if record_path.is_file():
                    record = json.loads(record_path.read_text(encoding="utf-8"))
                    if isinstance(record, Mapping):
                        generation_errors = list(record.get("errors") or [])
            except (OSError, ValueError):
                generation_errors = []
        if detail:
            message = "%s: %s" % (failure, detail) if failure else detail
        else:
            from_errors = "; ".join(
                "%s: %s" % (row.get("agent") or "agent",
                            row.get("error") or "spawn failed")
                for row in generation_errors if isinstance(row, Mapping))
            if from_errors:
                message = ("%s: %s" % (failure, from_errors)
                           if failure else from_errors)
            elif failure:
                message = failure
            else:
                message = "the coding pass produced no draft"
        return {"error": message,
                "stage_error": failure,
                "generation_errors": generation_errors,
                "knowledge": "%s/%s" % (phase, role)}

    def judge_agent(role: str, prompt: str, meta: Mapping[str, Any], scope) -> Dict[str, Any]:
        """One direct completion for the verdict, not another coding pass.

        A coding phase agent returns a stage record, not a verdict. The judge is
        therefore the one direct model call in the structure: the first provider
        record that answers, through the shared provider store. No record or no
        answer is a failed judge (fail closed), never a fabricated ACCEPT.
        """
        allowed, budget_error, prompt = budgeted(role, "judge", prompt)
        if not allowed:
            raise RuntimeError(budget_error)
        from adverge.inference import chat
        from adverge.routing import provider_store

        # The provider records name keys by environment variable; the shared
        # store is what puts them in it. Without this the judge saw every record
        # as unauthenticated (401/410) and no run could be accepted.
        try:
            from adverge.security import secrets_store as _secrets
            _secrets.load_env_file()
        except Exception:  # noqa: BLE001 - a missing store is named by the call
            _secrets = None
        records = []
        try:
            from adverge.routing import ac_routing
            audit_route = ac_routing.resolve_stage_route(
                "audit", config, session)
            if audit_route.get("ok") and audit_route.get("record"):
                routed = dict(audit_route["record"])
                records.append((routed,
                                provider_store.resolve_agent_key(routed)))
        except Exception:  # noqa: BLE001 - named record loop below remains
            records = []
        seen_ids = {str(record.get("id") or "") for record, _key in records}
        for record in provider_store.records():
            if str(record.get("id") or "") in seen_ids:
                continue
            if not str(record.get("base_url") or "").strip():
                continue
            api_key = provider_store.resolve_agent_key(record)
            if not api_key and _secrets is not None:
                try:
                    api_key = _secrets.secret(
                        str(record.get("api_key_env") or "")) or ""
                except Exception:  # noqa: BLE001 - try the next record
                    api_key = ""
            records.append((record, api_key))
        # A record whose key resolves is a real candidate; an unauthenticated one
        # still gets a turn (a local endpoint needs no key), but after the useful
        # ones. A live run's judge once lost every record to one transient error,
        # so each is retried once before the next.
        records.sort(key=lambda pair: (not pair[1],))
        errors = []
        for record, api_key in records:
            model = str(record.get("model") or record.get("default_model")
                        or ((record.get("models") or [{}])[0].get("id")
                            if record.get("models") else "") or "")
            for attempt in (1, 2):
                try:
                    reply = chat.complete(
                        record, prompt, model=model, api_key=api_key,
                        max_tokens=8192, temperature=0.0, timeout=180.0)
                    text = str((reply or {}).get("text") or "")
                    if text.strip():
                        return {"text": text}
                    errors.append("%s: empty reply (attempt %d)"
                                  % (record.get("id"), attempt))
                except Exception as exc:  # noqa: BLE001 - try again, then next
                    errors.append("%s: %s (attempt %d)"
                                  % (record.get("id"), exc, attempt))
        raise RuntimeError("no provider record answered the phased judge: %s"
                           % ("; ".join(errors[-6:]) or "no records"))

    def check_agent(role: str, prompt: str, meta: Mapping[str, Any], scope) -> Dict[str, Any]:
        if judge_fn is None:
            return judge_agent(role, prompt, meta, scope)
        allowed, budget_error, prompt = budgeted(
            role, str(meta.get("phase") or meta.get("step") or "check"), prompt)
        if not allowed:
            return {"text": "", "error": budget_error}
        return judge_fn(role, prompt, meta, scope)

    runtime = ActivityRegistry(
        task_id, workers=workers,
        events_path=task_dir / "runtime" / "events.jsonl")

    if chosen_pattern != "general":
        # A task-specific pattern from the catalogue. The general structure keeps
        # the PhaseRunner path the measurements were taken on.
        pattern_inputs = {key: task_description
                          for key, _label in resolve_pattern(chosen_pattern).inputs}
        pattern_summary = PatternRunner(
            task_id=task_id, task_dir=task_dir, run_agent=run_agent,
            check=check_agent, pattern_id=chosen_pattern,
            runtime=runtime,
            inputs=pattern_inputs, work_kind=str(work["kind"]),
            workers=workers, goal=task_description,
            config=config, session=session, coordination=coordination,
            split_synthesis=bool(session.get("split_synthesis")
                                   or mode_cfg.get("split_synthesis", False))).run()
        result = {
            "task_id": task_id,
            "mode": "swarm_phased",
            "status": ("completed" if pattern_summary["status"] == "completed"
                       else pattern_summary["status"]),
            "verdict": ("ACCEPT" if pattern_summary["status"] == "completed"
                        else "REJECT"),
            "attempts": len(pattern_summary["attempts"]),
            "runtime": snapshot_from(runtime),
            "agent_mode": agent_mode,
            "pattern": pattern_summary["pattern"],
            "pattern_name": pattern_summary["pattern_name"],
            "work_kind": pattern_summary["work_kind"],
            "work_kind_confidence": work["confidence"],
            "work_kind_evidence": work["evidence"],
            "work_kind_low_confidence": work["low_confidence"],
            "structure": pattern_summary["pattern_name"],
            "diversity": None,
            "phased": pattern_summary,
            "pattern_report": pattern_summary.get("report_path"),
            "final_output": pattern_summary["final_output"],
            "coordination": coordination.summary(),
            "budget": budget.to_dict(),
            "reminders": reminders[:40],
        }
        if pattern_summary["status"] != "completed":
            result["reason"] = ("; ".join(pattern_summary.get("unresolved") or [])
                                or "pattern check not accepted")
        if cost_tracker is not None:
            result["cost"] = cost_tracker.status()
        _save_result(task_dir, result)
        return result

    summary = PhaseRunner(
        task_id=task_id, task_dir=task_dir, run_agent=run_agent,
        judge=check_agent,
        runtime=runtime,
        explorers=explorers, team_size=team, rounds=rounds,
        max_retries=retries, workers=workers,
        goal=task_description, coordination=coordination).run(task_description)

    accepted = summary.get("status") == "completed"
    final_source = str(summary.get("final_output") or "")
    final_text = ""
    if final_source:
        try:
            final_text = Path(final_source).read_text(encoding="utf-8",
                                                      errors="replace")
        except OSError:
            final_text = ""
    # The console serves `final/stage_output.md` for every mode; write the
    # phased result there too, while `final_output` keeps naming the judge's
    # own artifact (the accepted proof or the gap report).
    write_final(task_dir, task_id, "swarm_phased", [{
        "stage": 0,
        "winner": "judge" if accepted else "",
        "passed": bool(accepted),
        "verdict": summary.get("verdict"),
        "output": final_text,
    }], status="completed" if accepted else "failed")

    result: Dict[str, Any] = {
        "task_id": task_id,
        "mode": "swarm_phased",
        "status": summary.get("status", "failed"),
        "verdict": summary.get("verdict"),
        "attempts": summary.get("attempts", 0),
        "runtime": snapshot_from(runtime),
        "agent_mode": agent_mode,
        "pattern": chosen_pattern,
        "work_kind": work["kind"],
        "work_kind_confidence": work["confidence"],
        "work_kind_evidence": work["evidence"],
        "work_kind_low_confidence": work["low_confidence"],
        "structure": summary.get("structure", STRUCTURE),
        "diversity": _last_diversity(summary),
        "phased": summary,
        "final_output": final_source,
        "agents": roster,
        "stages": stages,
        "coordination": coordination.summary(),
        "budget": budget.to_dict(),
        "reminders": reminders[:40],
    }
    if not accepted:
        result["reason"] = summary.get("reason") or "not accepted"
    if cost_tracker is not None:
        result["cost"] = cost_tracker.status()
    _save_result(task_dir, result)
    return result


run = run_swarm_phased
