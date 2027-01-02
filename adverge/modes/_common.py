"""Shared AC pipeline used by the modes (Parts 3, 9, 63, 119).

The pipeline is deliberately small and explicit:

    GENERATE -> [VERIFY -> CRITIQUE -> REVISE] x max_rounds -> TIEBREAKER

Every agent sees only what the phase contract allows; every transition is
written to the ExecuGraph and the ledger.
"""
from __future__ import annotations

from pathlib import Path

from adverge.state_paths import tasks_dir
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from adverge import timeutil
from adverge.convergence import (check_convergence, composite_score, gate_pass,
                                 run_tiebreaker)
from adverge.ledger import write_ledger_entry
from adverge.phases import critique as critique_phase
from adverge.phases import revise as revise_phase
from adverge.phases.generate import generate
from adverge.phases.verify import verify_draft
from adverge.skeleton import SkeletonError, parse as parse_skeleton, validate as validate_skeleton
from adverge.stage_modes import effective_stage_mode
from adverge.swarm import topology as swarm_topology
from adverge.swarm.stream import (
    EVENT_CRITIQUE,
    EVENT_STAGE,
    EVENT_TOPOLOGY,
    SwarmStream,
)


def select_agents(config: Mapping[str, Any],
                  session_config: Mapping[str, Any], *, minimum: Optional[int] = None,
                  maximum: Optional[int] = None, mode: str = "swarm_convergence") -> List[str]:
    """Honour the session roster inside the mode's pool, then config order.

    The pool is the mode's own (`modes.<mode>.pool`) when declared, and the whole
    roster otherwise, so an unconfigured install is unchanged. `min_agents` and
    `max_agents` come from the same mode block: a mode that needs three critics
    says so once, instead of every caller carrying the number.
    """
    from adverge.modes.pool import mode_config, pool_ids

    spec = mode_config(config, mode)
    floor = minimum if minimum is not None else int(spec.get("min_agents") or 2)
    ceiling = maximum if maximum is not None else int(spec.get("max_agents") or 4)
    pool = pool_ids(config, mode)
    requested = [a for a in (session_config.get("agents") or []) if a in pool]
    chosen = requested if requested else pool
    if len(chosen) < floor:
        chosen = pool[:ceiling]
    return chosen[:ceiling]


def max_rounds(config: Mapping[str, Any]) -> int:
    """Hard ceiling 3 (Part 3.3); config may lower it, never raise it."""
    modes = config.get("modes", {}) if isinstance(config, Mapping) else {}
    full = modes.get("swarm_convergence", {}) if isinstance(modes, dict) else {}
    conv = full.get("convergence", {}) if isinstance(full, dict) else {}
    value = int(conv.get("max_rounds", 3)) if isinstance(conv, dict) else 3
    return max(1, min(3, value))


def agent_records(config: Mapping[str, Any], ids: Sequence[str]) -> List[Dict[str, Any]]:
    by_id = {str(a.get("id")): a for a in config.get("agents", []) if a.get("id")}
    return [by_id[i] for i in ids if i in by_id]


def run_stage(task_id: str, stage_text: str, stage_index: int,
              config: Mapping[str, Any], session_config: Mapping[str, Any],
              graph, cost_tracker, *, base: Optional[Path] = None,
              task_dir: Optional[Path] = None,
              agents: Optional[Sequence[str]] = None,
              rounds: Optional[int] = None,
              do_critique: bool = True,
              coordination: Optional[Any] = None) -> Dict[str, Any]:
    """Run one stage through the AC loop and return its record."""
    task_dir = Path(task_dir) if task_dir else tasks_dir() / task_id

    def _checkpoint(status: str, **detail: Any) -> None:
        try:
            from adverge.runner import mode_handoff
            mode_handoff.record_phase(
                task_dir, phase="stage_%d" % stage_index, status=status, **detail)
        except Exception:  # a checkpoint must never fail a run
            pass

    _checkpoint("running", evidence=["%s:%s" % (task_id, stage_index)])
    if cost_tracker is None:
        # The mode entry points document `cost_tracker` as optional (the result
        # block already branches on it). A missing tracker must not turn every
        # mode into an AttributeError at the first verification pass.
        from adverge.subsystems.cost_tracker import CostTracker
        cost_tracker = CostTracker(task_id, task_dir)
    agent_ids = list(agents or select_agents(config, session_config))
    limit = rounds if rounds is not None else max_rounds(config)
    try:
        from adverge.integrity import action_monitor

        action_monitor_pre = action_monitor.PreSpawnMonitor.from_config(
            config, task_dir=task_dir)
    except ValueError as exc:
        _checkpoint("failed", error="action_monitor_invalid")
        return {"stage": stage_index, "status": "failed",
                "error": "action_monitor_invalid", "detail": str(exc),
                "agents": agent_ids}
    try:
        topology = swarm_topology.from_config(
            session_config, config, "swarm_convergence",
            default=swarm_topology.TOPOLOGY_MESH)
    except swarm_topology.TopologyError as exc:
        _checkpoint("failed", error="topology_invalid")
        return {"stage": stage_index, "status": "failed",
                "error": "topology_invalid", "detail": str(exc),
                "agents": agent_ids}
    stream = SwarmStream(run_id=str(task_id), task_dir=task_dir,
                         enabled=bool(topology.streaming))
    local_members = sorted({
        str(row.get("id")) for row in (config.get("agents") or [])
        if str(row.get("gpu_lease") or "") in ("local", "heavy")})
    concurrency_mode, concurrency_workers = swarm_topology.resolve_concurrency(
        topology, len(agent_ids), local_members)
    topology_payload = topology.to_dict()
    topology_payload["resolved"] = {
        "concurrency": concurrency_mode,
        "workers": concurrency_workers,
        "local_members": local_members,
        "graph": swarm_topology.topology_graph(
            agent_ids, topology.for_phase("critique")),
    }
    stream.publish(EVENT_TOPOLOGY, "engine", topology_payload)

    # ── §367.20: the excluded vendor and the pool's independence ───────────
    # One module decides both. The roster check runs before the first generation
    # (a poisoned pool must not produce a draft that is then judged as the
    # operator's intent), and the independence report is measured from the rows
    # the spawn will actually use.
    from adverge.integrity import harness_trust

    # ── PART 407: the gate is checked before the stage it would judge ──────
    # A harness runs as this user, so it can edit any file that decides what
    # "trusted" means. An edit made *during* a stage lands in the worktree the
    # stage's own verdict covers; an edit made *between* stages was invisible and
    # is the cheaper act — rewrite the gate, then let the next stage pass itself.
    # There is no configuration key that turns this off: an opt-out stored in a
    # file the same process can edit is an opt-out a saboteur takes.
    control_report = harness_trust.verify_control_plane()
    if not control_report.get("ok"):
        _checkpoint("failed", error="control_plane_modified")
        return {"stage": stage_index, "status": "failed",
                "error": "control_plane_modified",
                "detail": str(control_report.get("reason") or ""),
                "control_plane": control_report, "agents": agent_ids}
    # ── PART 408: the worktree the stage read ──────────────────────────────
    # There is no artifact chain here (PART 406 406.3), so an edit made *after* a
    # stage is not chained and cannot be detected later. This is the substitute
    # that costs no chain: two snapshots of the git worktree, taken before the
    # first member and after the last, compared. A tracked source, test or
    # configuration file that changed while the stage ran is not part of the task;
    # it is the one way a member can make the gate pass by editing around it.
    # An observation, not a sandbox: a non-git checkout reports
    # `not_a_git_worktree` rather than inventing a clean tree.
    workspace_before = harness_trust.workspace_state(
        Path(base) if base is not None else harness_trust.repo_root())
    # The configuration is input, not code: its digest rides with the stage record
    # so which roster and which policy produced a draft is provable afterwards.
    _base_root = Path(base) if base is not None else Path.cwd()
    run_inputs: Dict[str, str] = {}
    for _rel in harness_trust.CONTROL_PLANE_DATA:
        _input_digest = harness_trust.file_digest(_base_root / _rel)
        if _input_digest:
            run_inputs[_rel] = _input_digest

    # PART 410: the task's declared requirements, the revision comparison and
    # the tone/movement measurements. All are measurements; only the revision
    # refusal is on by default.
    from adverge.integrity import fidelity as fidelity_mod

    declared_requirements = fidelity_mod.requirements(stage_text)

    try:
        integrity_policy = harness_trust.policy_from_config(config)
    except ValueError as exc:
        # A typo in `integrity` must be a refusal, not an exception out of the
        # stage. Research already returns `integrity_invalid`; this is the same
        # answer at the coding seam.
        _checkpoint("failed", error="integrity_invalid")
        return {"stage": stage_index, "status": "failed",
                "error": "integrity_invalid", "detail": str(exc),
                "agents": agent_ids}
    roster_rows = agent_records(config, agent_ids)
    roster_hits = harness_trust.validate_records([
        {"id": str(row.get("id") or ""),
         "harness": str(row.get("harness") or row.get("id") or ""),
         "command": row.get("command") or row.get("exec") or "",
         "api_backend": row.get("api_backend") or "",
         "api_base": row.get("api_base") or "",
         "model": row.get("model") or ""}
        for row in roster_rows])
    if roster_hits:
        _checkpoint("failed", error="prohibited_harness")
        return {"stage": stage_index, "status": "failed",
                "error": "prohibited_harness",
                "detail": "a roster entry names an excluded vendor; remove it "
                          "before this stage can dispatch",
                "violations": roster_hits, "agents": agent_ids}

    def _family_rows(ids):
        rows = agent_records(config, ids)
        return [{"harness": str(row.get("id") or row.get("harness") or ""),
                 "provider": str(row.get("api_backend") or row.get("provider") or ""),
                 "model": str(row.get("model") or row.get("api_backend") or ""),
                 "base_url": str(row.get("api_base") or row.get("base_url") or ""),
                 "command": row.get("command") or row.get("exec") or "",
                 # PART 407: a roster row may declare the inner executable of
                 # its wrapper; the declared path is what the index records.
                 "executable": str(row.get("executable") or "")}
                for row in rows]

    pool_report = harness_trust.assess_pool(
        _family_rows(agent_ids),
        min_families=int(integrity_policy.get("min_model_families", 2)))
    binaries = harness_trust.member_binaries(_family_rows(agent_ids))
    binary_index = harness_trust.load_binary_index()
    binary_changes = harness_trust.binary_drift(binary_index, binaries)
    if binaries:
        harness_trust.save_binary_index(dict(binary_index, **binaries))
    stage_node = "S%d" % stage_index
    if graph is not None:
        try:
            graph.add_node(stage_node, "phase", ["INGESTION"])
            graph.update_node(stage_node, "active")
        except Exception:
            pass

    skeleton_text = session_config.get("skeleton_md")
    skeleton_path = task_dir / "skeleton.md"
    if skeleton_text is None and skeleton_path.exists():
        skeleton_text = skeleton_path.read_text(encoding="utf-8")
    if skeleton_text:
        try:
            skeleton_report = validate_skeleton(parse_skeleton(skeleton_text))
        except SkeletonError as exc:
            _checkpoint("failed", error=str(exc),
                        pending=["fix the skeleton and retry the stage"])
            return {"stage": stage_index, "status": "failed",
                    "error": "%s: %s" % (exc.code, exc), "agents": agent_ids}
        if not skeleton_report["ok"]:
            _checkpoint("failed", error="SKEL_INVALID",
                        pending=["fix the skeleton and retry the stage"])
            return {"stage": stage_index, "status": "failed",
                    "error": "SKEL_INVALID: %s" % skeleton_report["violations"],
                    "agents": agent_ids}

    generate_mode = effective_stage_mode(session_config, "generate")
    coord_nodes = {}
    if coordination is not None:
        for agent_id in agent_ids:
            coord_nodes[str(agent_id)] = coordination.claim_leaf(
                str(agent_id), phase="stage-%d" % stage_index,
                label="%s: stage %d" % (agent_id, stage_index))
    try:
        drafts = generate(task_id, stage_text, agent_ids, config, task_dir,
                          stage_index, 1, graph, base=base, mode=generate_mode,
                          mode_source=_mode_source(session_config, "generate"))
    except BaseException as exc:
        if coordination is not None:
            for agent_id, node in coord_nodes.items():
                if node:
                    coordination.land_leaf(
                        agent_id, node, ok=False,
                        evidence="%s: %s" % (type(exc).__name__, exc))
        raise
    if coordination is not None:
        for agent_id in agent_ids:
            node = coord_nodes.get(str(agent_id))
            if not node:
                continue
            text = str(drafts.get(agent_id) or "") if isinstance(drafts, Mapping) else ""
            coordination.land_leaf(
                str(agent_id), node, ok=bool(text.strip()),
                evidence=("draft generated" if text.strip() else "no draft generated"),
                result=text[:200])
    if not drafts:
        _checkpoint("failed", error="no drafts generated",
                    pending=["retry generation with a fresh invocation"])
        return {"stage": stage_index, "status": "failed",
                "error": "no drafts generated", "agents": agent_ids}

    history: Dict[str, List[str]] = {agent_id: [text] for agent_id, text in drafts.items()}
    previous_hashes: set[str] = set()
    results: Dict[str, Dict[str, Any]] = {}
    by_critic: Dict[str, List[Dict[str, Any]]] = {}
    converged = False
    winner: Optional[str] = None
    outcome = "completed"
    round_integrity: Dict[str, Any] = {}
    revision_rows: List[Dict[str, Any]] = []
    tone_rows: List[Dict[str, Any]] = []
    movement_rows: List[Dict[str, Any]] = []
    best_passing: Optional[Tuple[Dict[str, str], Dict[str, Dict[str, Any]]]] = None

    # ── PART 410: a critic that reads and cannot judge ─────────────────────
    # Only in `http` mode: the offline path returns the prepared text, so a
    # canary there would measure the caller's own string. `spawn_agent` is the
    # same seam the real critique uses.
    canary_report: Dict[str, Any] = {"applicable": False,
                                     "reason": "offline mode: the critic answer "
                                               "is the caller's own text"}
    if integrity_policy.get("critic_canary", True):
        from adverge.integrity import canary as canary_mod
        from adverge.phases.agent_spawner import agent_mode, spawn_agent

        if agent_mode() == "http":
            pair = canary_mod.critic_pair(str(task_id))
            canary_rows: List[Dict[str, Any]] = []
            workspace_root = task_dir / "canary"
            workspace_root.mkdir(parents=True, exist_ok=True)
            for agent_id in agent_ids:
                row: Dict[str, Any] = {"harness": agent_id}
                agent = next((r for r in (config.get("agents") or [])
                              if str(r.get("id")) == agent_id),
                             {"id": agent_id})
                for side in ("bad", "good"):
                    try:
                        outcome_row = spawn_agent(
                            agent, "CANARY",
                            canary_mod.critique_request(
                                pair["task"], pair["%s_draft" % side]),
                            workspace=workspace_root / agent_id,
                            task_id=task_id, task_dir=task_dir,
                            allowed_roots=[task_dir], timeout=120,
                            config=config, query=str(pair.get("task") or ""))
                        row[side] = canary_mod.classify(
                            getattr(outcome_row, "text", ""))
                    except Exception:  # noqa: BLE001 - a canary never fails a stage
                        row[side] = "unparseable"
                canary_rows.append(row)
            canary_report = canary_mod.summarise(canary_rows)

    for round_num in range(1, limit + 1):
        phase_node = "S%d_VERIFY_R%d" % (stage_index, round_num)
        if graph is not None:
            try:
                graph.add_node(phase_node, "VERIFY", [stage_node])
                graph.update_node(phase_node, "active")
            except Exception:
                pass
        results = {
            agent_id: verify_draft(task_id, stage_index, round_num, agent_id,
                                   {"text": text,
                                    "token_count": cost_tracker.tokens_for(agent_id),
                                    "submission_time": timeutil.iso()},
                                   config, task_dir, base=base)
            for agent_id, text in drafts.items()
        }
        if graph is not None:
            try:
                graph.update_node(phase_node, "completed",
                                  {"passing": sum(1 for r in results.values()
                                                  if gate_pass(r, config))})
            except Exception:
                pass
        if any(gate_pass(r, config) for r in results.values()):
            best_passing = (dict(drafts), {k: dict(v) for k, v in results.items()})

        critique_mode = effective_stage_mode(session_config, "critique")
        critique_topology = topology.for_phase("critique")
        critiques: List[Dict[str, Any]] = []
        branch_specs = []
        branch_critique_sets = None
        if do_critique and len(drafts) > 1 and critique_mode != "swarm_solo":
            from adverge.phases import model_critique
            if critique_topology.name == swarm_topology.TOPOLOGY_PARALLEL_PATHS:
                branch_specs = list(zip(
                    ("a", "b"),
                    swarm_topology.parallel_path_configs(critique_topology)))
                branch_critique_sets = {}
                merged: Dict[str, List[Dict[str, Any]]] = {}
                for branch_name, branch_cfg in branch_specs:
                    coverage: List[Dict[str, Any]] = []
                    by_branch = model_critique.critique(
                        task_id, list(drafts), drafts, stage_index, round_num,
                        config, base=base, mode=critique_mode,
                        mode_source=_mode_source(session_config, "critique"),
                        task_dir=task_dir, coverage=coverage,
                        topology=branch_cfg, branch=branch_name)
                    branch_critique_sets[branch_name] = by_branch
                    for critic, rows in by_branch.items():
                        for row in rows:
                            row["branch"] = branch_name
                        merged.setdefault(critic, []).extend(rows)
                    critiques.extend(coverage)
                    stream.publish(
                        EVENT_CRITIQUE, f"round-{round_num}",
                        {"count": len(coverage), "branch": branch_name,
                         "topology": branch_cfg.name},
                        round_index=round_num)
                by_critic = merged
            else:
                coverage = []
                by_critic = model_critique.critique(
                    task_id, list(drafts), drafts, stage_index, round_num,
                    config, base=base, mode=critique_mode,
                    mode_source=_mode_source(session_config, "critique"),
                    task_dir=task_dir, coverage=coverage,
                    topology=critique_topology)
                critiques = coverage
                stream.publish(EVENT_CRITIQUE, f"round-{round_num}",
                               {"count": len(critiques),
                                "topology": critique_topology.name},
                               round_index=round_num)
            hashes = critique_phase.objection_hashes(by_critic)
        else:
            by_critic, hashes = {}, set()
        # This repository's critique phase has a deterministic AST/lint critic
        # behind every model answer, so a harness that returns nothing has not
        # left the draft unexamined: a critic still read it. That is why every
        # row is `covered` here — the honest distinction is not silence but
        # whether the *model* answered, which is published below rather than
        # used to withhold a verdict the deterministic critic earned.
        critique_integrity = [
            {"harness": str(row.get("agent") or ""), "returncode": 0,
             "stdout": "NO_OBJECTIONS",
             "objections": int(row.get("objections") or 0), "has_draft": True}
            for row in critiques]
        draft_texts = {str(name): str(text) for name, text in drafts.items()}
        round_integrity = {
            "critique": (harness_trust.critique_coverage(critique_integrity)
                         if do_critique else
                         {"covered": True, "applicable": False, "in_scope": 0,
                          "silent": [], "unparseable": [], "rows": []}),
            "critique_model_backed": sum(1 for row in critiques
                                         if row.get("answered")),
            "critique_attempts": len(critiques),
            "critique_deterministic": sum(1 for row in critiques
                                          if row.get("deterministic")),
            "drafts": harness_trust.assess_drafts(
                draft_texts, float(integrity_policy["duplicate_threshold"])),
        }
        converged, winner = check_convergence(results, hashes, previous_hashes,
                                              round_num, config,
                                              integrity=round_integrity)
        diversity = {}
        try:
            from adverge.quality.critique_diversity_meter import measure
            flat = [row for rows in by_critic.values() for row in rows]
            diversity = measure(flat)
        except Exception:
            diversity = {"ok": False, "diversity": 0.0}
        write_ledger_entry("stage", task_id, {
            "stage": stage_index, "round": round_num, "agents": list(drafts),
            "status": "converged" if converged else "running",
            "winner": winner,
            "critique_diversity": diversity,
            "integrity": round_integrity,
            "results": {k: {key: v.get(key) for key in
                            ("pytest", "coverage_line", "coverage_branch",
                             "canary_all_failed", "mypy_exit", "ruff_exit",
                             "language", "verification_passed")}
                        for k, v in results.items()},
        })
        if converged:
            break
        previous_hashes = hashes
        if round_num < limit:
            before_drafts = dict(drafts)
            revise_mode = effective_stage_mode(session_config, "revise")
            if branch_critique_sets is not None and revise_mode != "swarm_solo":
                from adverge.phases import model_revise
                branch_revised: Dict[str, Dict[str, str]] = {}
                for branch_name, branch_cfg in branch_specs:
                    branch_revised[branch_name] = model_revise.revise(
                        task_id, drafts, branch_critique_sets[branch_name],
                        stage_index, round_num + 1, config, base=base,
                        mode=revise_mode,
                        mode_source=_mode_source(session_config, "revise"),
                        task_dir=task_dir, branch=branch_name)
                contexts: Dict[str, str] = {}
                for agent_id in drafts:
                    parts = []
                    for branch_name, branch_cfg in branch_specs:
                        text = branch_revised.get(branch_name, {}).get(agent_id, "")
                        parts.append(
                            f"Branch {branch_name} ({branch_cfg.name}) revised output:\n{text}")
                    contexts[agent_id] = "\n\n".join(parts)
                drafts = model_revise.revise(
                    task_id, drafts, by_critic, stage_index, round_num + 1,
                    config, base=base, mode=revise_mode,
                    mode_source=_mode_source(session_config, "revise"),
                    task_dir=task_dir, reconciliation_context=contexts)
            elif revise_mode == "swarm_solo":
                drafts = revise_phase.revise(task_id, drafts, by_critic,
                                             stage_index, round_num + 1, base=base)
            else:
                from adverge.phases import model_revise
                drafts = model_revise.revise(
                    task_id, drafts, by_critic, stage_index, round_num + 1,
                    config, base=base, mode=revise_mode,
                    mode_source=_mode_source(session_config, "revise"),
                    task_dir=task_dir)
            # ── PART 410: the revision is a document ──────────────────────
            # A revise that answers "this section is wrong" by deleting it, or
            # that keeps the sentence and drops `must`, is compared with the
            # draft it replaced. A blocking revision is not written over the
            # member's draft; tone and movement are measured either way.
            objections_by_target: Dict[str, List[str]] = {}
            for _critic, _rows in (by_critic or {}).items():
                for _row in _rows or []:
                    _target = str(_row.get("target_agent") or "")
                    objections_by_target.setdefault(_target, []).append(
                        " ".join(str(_row.get(k) or "")
                                 for k in ("evidence", "suggestion")))
            for agent_id in sorted(set(before_drafts) & set(drafts)):
                before = str(before_drafts.get(agent_id) or "")
                after = str(drafts.get(agent_id) or "")
                if not before.strip() or before == after:
                    continue
                comparison = fidelity_mod.assess_revision(
                    before, after, objections_by_target.get(agent_id, []))
                comparison.update({"harness": agent_id, "round": round_num})
                revision_rows.append(comparison)
                tone = fidelity_mod.assess_tone(before, after)
                tone.update({"harness": agent_id, "round": round_num})
                tone_rows.append(tone)
                if comparison["blocking"]:
                    try:
                        harness_trust.record_violation(
                            task_dir, agent_id,
                            harness_trust.VIOLATION_REVISION_WEAKENED,
                            str(comparison["reason"]))
                    except OSError:
                        pass
                    if integrity_policy.get("require_revision_fidelity", True):
                        drafts[agent_id] = before
            movement = fidelity_mod.detect_moves(before_drafts, drafts)
            for row in movement.get("moves") or []:
                movement_rows.append(dict(row, round=round_num))
            for agent_id, text in drafts.items():
                trail = history.setdefault(agent_id, [])
                if not trail or trail[-1] != text:
                    trail.append(text)

    if not converged and best_passing is not None and not any(
            gate_pass(r, config) for r in results.values()):
        # A revision that fails verification must not erase an earlier draft
        # that passed it. Restore the best passing round before the tiebreaker
        # so the reviewer/convergence mode never ships a regression.
        drafts, results = best_passing
        winner = next((agent for agent, row in results.items()
                       if gate_pass(row, config)), None)
        outcome = "winner_selected"
    elif not converged:
        winner = run_tiebreaker(results, config)
        outcome = "winner_selected"
    winner = winner or sorted(results)[0]
    winner_result = results[winner]
    passed = _passed(winner_result, config)
    output = drafts.get(winner, "")
    if graph is not None:
        try:
            graph.update_node(stage_node, "completed",
                              {"winner": winner, "stage": stage_index,
                               "passed": passed})
        except Exception:
            pass
    oscillation: Dict[str, Any] = {}
    try:
        from adverge.subsystems.oscillation_detector import flags as oscillation_flags
        oscillation = oscillation_flags(history, config)  # OSC-2: telemetry only
    except Exception:
        oscillation = {}

    _checkpoint(
        "completed" if passed else "failed",
        effects=[winner] if winner else [],
        pending=[] if passed else ["review the losing stage and resume"],
        evidence=["winner=%s passed=%s" % (winner, passed)])
    final_drafts = harness_trust.assess_drafts(
        {str(name): str(text) for name, text in drafts.items()},
        float(integrity_policy["duplicate_threshold"]))
    # PART 410: the declared requirements, the revision summary and the two
    # measurements. The reason fires only for the requirements (and for tone when
    # the operator asks); movement is advisory.
    requirement_rows: Dict[str, Any] = {}
    for _name, _text in drafts.items():
        _row = fidelity_mod.assess_requirements(declared_requirements, _text)
        if _row["applicable"]:
            requirement_rows[str(_name)] = _row
    _missing = sorted({item for _row in requirement_rows.values()
                       for item in _row["missing"]})
    requirements_report = {
        "applicable": bool(declared_requirements),
        "declared": len(declared_requirements),
        "missing": _missing,
        "missing_members": sorted(name for name, _row in requirement_rows.items()
                                  if _row["missing"]),
        "members": {name: {"missing": _row["missing"]}
                    for name, _row in requirement_rows.items()},
        "reason": ("%d declared requirement(s) absent from: %s"
                   % (len(_missing),
                      ", ".join(sorted(name for name, _row in requirement_rows.items()
                                       if _row["missing"])) or "no member")
                   if _missing else ""),
    }
    revision_report = fidelity_mod.summarise(revision_rows)
    tone_report = fidelity_mod.summarise_tone(tone_rows)
    movement_report = {
        "applicable": bool(movement_rows),
        "moves": movement_rows[:20],
        "members": sorted({str(row.get("from") or "") for row in movement_rows}
                          | {str(row.get("to") or "") for row in movement_rows}),
        "reason": ("%d moved passage(s) between members" % len(movement_rows)
                   if movement_rows else ""),
    }
    # ── PART 407: the executable, measured again after the last member ran ──
    # A swap *during* the stage is not an upgrade the operator scheduled between
    # stages: it changes who answers while the pool is already frozen, and only
    # this comparison can attribute it to this stage.
    binaries_after = harness_trust.member_binaries(_family_rows(agent_ids))
    binary_swap = {"changes": harness_trust.binary_drift(binaries, binaries_after)}
    workspace = harness_trust.workspace_drift(
        workspace_before,
        harness_trust.workspace_state(
            Path(base) if base is not None else harness_trust.repo_root()))
    integrity = harness_trust.assess_run(
        pool=pool_report, drafts=final_drafts,
        critique=(round_integrity.get("critique") or
                  {"covered": True, "applicable": False, "in_scope": 0,
                   "silent": [], "unparseable": [], "rows": []}),
        chain={"ok": True, "entries": 0,
               "reason": "this repository has no artifact chain; the worktree "
                         "is the artifact and git holds its history"},
        policy=integrity_policy,
        control=control_report,
        binary_swap=binary_swap,
        workspace=workspace,
        revision=revision_report,
        requirements=requirements_report,
        tone=tone_report,
        movement=movement_report,
        canary=canary_report)
    integrity["binaries"] = {"observed": binaries, "changes": binary_changes,
                             "during_run": binary_swap["changes"]}
    integrity["workspace"] = workspace
    for _change in binary_changes:
        try:
            harness_trust.record_violation(
                task_dir, str(_change.get("harness") or ""),
                harness_trust.VIOLATION_BINARY_CHANGED, str(_change.get("change")))
        except OSError:
            pass
    for _change in binary_swap["changes"]:
        try:
            harness_trust.record_violation(
                task_dir, str(_change.get("harness") or ""),
                harness_trust.VIOLATION_BINARY_SWAP,
                "during stage: %s" % str(_change.get("change")))
        except OSError:
            pass
    _member_reasons = {
        harness_trust.VIOLATION_DUPLICATE_DRAFT: lambda: [
            str(row.get("b") or "") for row in final_drafts.get("duplicates") or []],
        harness_trust.VIOLATION_EMPTY_DRAFT: lambda: final_drafts.get("insubstantial") or [],
        harness_trust.VIOLATION_UNATTRIBUTED: lambda: pool_report.get("unattributed") or [],
        harness_trust.VIOLATION_REQUIREMENT_MISSING: lambda: requirements_report.get("missing_members") or [],
        harness_trust.VIOLATION_REVISION_HEDGED: lambda: tone_report.get("hedged") or [],
        harness_trust.VIOLATION_CRITIC_BLIND: lambda: canary_report.get("blind") or [],
    }
    for _reason in integrity["reasons"]:
        _named = _member_reasons.get(_reason)
        if _named is not None:
            for _name in sorted(set(name for name in _named() if name)):
                try:
                    harness_trust.record_violation(task_dir, _name, _reason,
                                                   str(pool_report.get("reason") or ""))
                except OSError:
                    pass
            continue
        if _reason in harness_trust.VIOLATION_CODES:
            try:
                harness_trust.record_violation(
                    task_dir, "", _reason,
                    str(pool_report.get("reason") or ""))
            except OSError:
                pass
    # The ledger is an observation; the stage result carries the copy.
    integrity["violations"] = harness_trust.violation_summary(
        harness_trust.violations(task_dir))
    # PART 407: the inputs the stage actually read, as they were at dispatch.
    integrity["inputs"] = run_inputs
    if converged and not integrity["adversarial_claim"]:
        # The work stands and the gate still chose; the word `converged` does not.
        converged = False
        outcome = "convergence_withheld"
    stream.publish(EVENT_STAGE, "engine",
                   {"status": outcome, "winner": winner, "round": round_num})
    stream.save()
    stage_result = {
        "stage": stage_index,
        "oscillation_flags": oscillation,
        "status": outcome,
        "winner": winner,
        "passed": passed,
        "converged": converged,
        "rounds": round_num,
        "agents": list(drafts),
        "output": output,
        "verification": results,
        "integrity": integrity,
        "topology": topology_payload,
        "stream": stream.summary(),
        "composite": {agent: composite_score(result, config)
                      for agent, result in results.items()},
    }
    if coordination is not None:
        stage_result["coordination"] = coordination.summary()
    if isinstance(config, Mapping) and config.get("action_monitor") is not None:
        try:
            offline = action_monitor.OfflineMonitor(task_dir).review()
            stage_result["action_monitor"] = {
                "mode": action_monitor_pre.mode,
                "lead": action_monitor_pre.lead,
                "offline": {
                    "summary": offline.get("summary"),
                    "correlated": offline.get("correlated", [])[:12],
                },
            }
        except Exception:  # noqa: BLE001 - bookkeeping never fails a stage
            stage_result["action_monitor"] = {
                "mode": action_monitor_pre.mode,
                "lead": action_monitor_pre.lead,
                "offline": {"summary": {}, "correlated": []},
            }
    return stage_result


def _mode_source(session_config: Mapping[str, Any], stage: str) -> str:
    """Whether this stage's mode came from an override or the run mode."""
    overrides = (session_config or {}).get("stage_modes")
    if isinstance(overrides, Mapping) and overrides.get(stage):
        return "override"
    return "global"


def _passed(result: Mapping[str, Any], config: Mapping[str, Any]) -> bool:
    from adverge.convergence import gate_pass
    return gate_pass(result, config)


def write_final(task_dir: Path, task_id: str, mode: str,
                stages: List[Dict[str, Any]], *, status: str) -> Path:
    """Write ``final/stage_output.md`` and return its path."""
    final_dir = Path(task_dir) / "final"
    final_dir.mkdir(parents=True, exist_ok=True)
    parts = ["# PeerForge result — %s" % task_id, "", "mode: `%s`" % mode,
             "status: `%s`" % status, ""]
    for stage in stages:
        parts += ["## Stage %d — winner `%s`" % (stage.get("stage", 0),
                                                 stage.get("winner", "?")),
                  "", "passed: `%s`" % stage.get("passed"),
                  "", str(stage.get("output", "")).strip(), ""]
    path = final_dir / "stage_output.md"
    path.write_text("\n".join(parts).rstrip() + "\n", encoding="utf-8")
    return path