"""Mode: swarm_verifier — generators + verifier (Part 119, Fryxell).

Generators are independent; the verifier sees the verification results and the
drafts and selects a winner against an explicit threshold. The verifier cannot
overrule a failed verification gate.

The verifier is a real model turn when the HTTP agent transport is active and a
verifier route is available. Offline (or when no verifier route is available
before any request) the deterministic score selection is used, and the result
records that fallback explicitly. A verifier call that was attempted but failed
or returned an invalid decision fails the run rather than silently falling back
to an accepted verdict.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from adverge.state_paths import tasks_dir
from typing import Any, Dict, List, Mapping, Optional, Sequence

from adverge.convergence import composite_score, gate_pass
from adverge.agent_plan import resolve_plan
from adverge.modes._common import run_stage, write_final


def _agent_row(config: Mapping[str, Any], agent_id: str) -> Dict[str, Any]:
    for row in config.get("agents", []) or []:
        if isinstance(row, Mapping) and str(row.get("id") or "") == str(agent_id):
            return dict(row)
    return {"id": str(agent_id)}


def _safe(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", str(value or ""))[:64] or "verifier"


def _stage_drafts(task_dir: Path, agents: Sequence[str]) -> Dict[str, str]:
    """Read the generated drafts from the stage workspace when available."""
    drafts: Dict[str, str] = {}
    for agent_id in agents:
        for relative in (
                Path("work") / "s0" / "r1" / _safe(agent_id) / "revised.md",
                Path("work") / "s0" / "r1" / _safe(agent_id) / "draft.md"):
            path = task_dir / relative
            try:
                if path.is_file():
                    drafts[agent_id] = path.read_text(encoding="utf-8",
                                                       errors="replace")
                    break
            except OSError:
                continue
    return drafts


def _verifier_prompt(task_description: str, verification: Mapping[str, Any],
                     drafts: Mapping[str, str], scores: Mapping[str, float],
                     passing: Sequence[str], threshold: float,
                     config: Optional[Mapping[str, Any]] = None) -> str:
    rows: List[str] = []
    for agent_id in sorted(verification):
        result = verification.get(agent_id) or {}
        rows.append("- %s: verification_passed=%s composite=%.4f"
                    % (agent_id, gate_pass(result, config or {}),
                       scores.get(agent_id, 0.0)))
    draft_blocks: List[str] = []
    for agent_id in sorted(verification):
        text = str(drafts.get(agent_id) or "")
        if len(text) > 6000:
            text = text[:6000] + "\n... [truncated]"
        draft_blocks.append("### Draft by %s\n%s" % (agent_id, text or "(empty)"))
    return "\n".join([
        "You are the verifier for a multi-generator coding run.",
        "GOAL:",
        str(task_description or "")[:8000],
        "",
        "VERIFICATION RESULTS:",
        "\n".join(rows) or "(none)",
        "",
        "ELIGIBLE PASSING CANDIDATES: %s" % (", ".join(passing) or "none"),
        "THRESHOLD: %.3f" % float(threshold),
        "",
        "Select the best candidate. You may only select a candidate from the "
        "ELIGIBLE PASSING CANDIDATES list; you cannot overrule a failed "
        "verification gate. If no candidate is acceptable, reject.",
        "",
        "Return ONLY one JSON object:",
        '{"winner": "<agent id or empty>", "verdict": "accepted|rejected", '
        '"scores": {"<agent id>": 0.0}, "reason": "<short evidence>"}',
        "",
        "DRAFTS:",
        "\n\n".join(draft_blocks),
    ])


def _parse_verifier_reply(text: Any) -> Optional[Dict[str, Any]]:
    raw = str(text or "").strip()
    if not raw:
        return None
    fenced = raw
    if fenced.startswith("```"):
        lines = fenced.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        fenced = "\n".join(lines).strip()
    start, end = fenced.find("{"), fenced.rfind("}")
    if start >= 0 and end > start:
        try:
            payload = json.loads(fenced[start:end + 1])
        except (TypeError, ValueError):
            payload = None
        if isinstance(payload, Mapping):
            winner = str(payload.get("winner") or payload.get("selected")
                         or payload.get("chosen") or "").strip()
            raw_verdict = payload.get("verdict")
            if raw_verdict is None:
                accepted = payload.get("accepted")
                if accepted is True:
                    verdict = "accepted"
                elif accepted is False:
                    verdict = "rejected"
                else:
                    verdict = "accepted" if winner else "rejected"
            else:
                token = str(raw_verdict).strip().lower()
                verdict = ("accepted" if token in (
                    "accepted", "accept", "pass", "passed", "ok", "selected",
                    "winner_selected") else "rejected")
            scores = payload.get("scores")
            return {
                "winner": winner,
                "verdict": verdict,
                "scores": dict(scores) if isinstance(scores, Mapping) else {},
                "reason": str(payload.get("reason") or payload.get("gap")
                              or payload.get("explanation") or "")[:800],
            }
    # Plain-text reply: explicit WINNER and VERDICT lines.
    from adverge.orchestration.phases import parse_verdict

    match = re.search(
        r"(?im)^\s*(?:winner|selected|chosen)\s*[:\-=]\s*([A-Za-z0-9._-]+)", raw)
    verdict_word, reason = parse_verdict(raw)
    winner = match.group(1) if match else ""
    if not winner and not re.search(r"(?i)\b(accept|reject)\b", raw):
        return None
    return {"winner": winner, "verdict": verdict_word.lower(),
            "scores": {}, "reason": reason[:800]}


def _write_artifact(task_dir: Path, payload: Mapping[str, Any]) -> str:
    try:
        task_dir.mkdir(parents=True, exist_ok=True)
        path = task_dir / "verifier_result.json"
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(dict(payload), indent=2, sort_keys=True,
                                  default=str) + "\n", encoding="utf-8")
        tmp.replace(path)
        return str(path)
    except OSError:
        return ""


def _deterministic_fallback(verification: Mapping[str, Any],
                            scores: Mapping[str, float],
                            passing: Sequence[str],
                            stage_winner: Optional[str],
                            threshold: float,
                            reason: str) -> Dict[str, Any]:
    if passing:
        winner = max(passing, key=lambda agent: scores.get(agent, 0.0))
        verdict = ("accepted" if float(scores.get(winner, 0.0)) >= float(threshold)
                   else "rejected")
        if verdict == "rejected":
            reason = ("%s is above the verification gate but below the %.3f "
                      "threshold (composite %.4f)"
                      % (winner, float(threshold), float(scores.get(winner, 0.0))))
    else:
        winner = (max(scores, key=scores.get) if scores
                  else (stage_winner or None))
        verdict = "rejected"
    return {
        "mode": "deterministic_fallback",
        "called": False,
        "selected_by": "deterministic_fallback",
        "winner": winner,
        "verdict": verdict,
        "reason": reason,
        "fallback_reason": reason,
        "threshold": threshold,
    }


def run(task_id: str, task_description: str, config: Mapping[str, Any],
        session_config: Mapping[str, Any], graph, cost_tracker,
        *, base: Path | None = None, task_dir: Path | None = None) -> Dict[str, Any]:
    task_dir = Path(task_dir) if task_dir else tasks_dir() / task_id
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
    verification = stage.get("verification", {}) or {}
    scored = {agent: composite_score(result, config)
              for agent, result in verification.items()}
    passing = [agent for agent, result in verification.items()
               if gate_pass(result, config)]

    call_record: Dict[str, Any] = {
        "called": False, "ok": False, "error": "", "phase": "VERIFIER",
        "agent": verifier, "backend": "", "provider_id": "", "attempts": 0,
        "duration_ms": 0, "invocation": "",
    }
    decision: Optional[Dict[str, Any]] = None
    fallback_reason = ""
    if not verification:
        fallback_reason = "no verification results were produced"
        decision = _deterministic_fallback(
            verification, scored, passing, stage.get("winner"), threshold,
            fallback_reason)
    else:
        from adverge.phases.agent_spawner import agent_mode, spawn_agent

        if agent_mode() != "http":
            fallback_reason = "agent transport is offline"
        else:
            verifier_row = _agent_row(config, verifier)
            drafts = _stage_drafts(task_dir, list(verification))
            if not drafts and stage.get("output"):
                drafts = {str(stage.get("winner") or generators[0]):
                          str(stage.get("output"))}
            prompt = _verifier_prompt(task_description, verification,
                                      drafts, scored, passing, threshold,
                                      config)
            workspace = (task_dir / "work" / "s0" / "r0"
                         / ("verifier_%s" % _safe(verifier)))
            call_record["called"] = True
            try:
                outcome = spawn_agent(
                    verifier_row, "VERIFIER", prompt,
                    workspace=workspace, task_id=task_id,
                    prepared_text=json.dumps({
                        "winner": (passing[0] if passing else ""),
                        "verdict": "accepted" if passing else "rejected",
                        "reason": "deterministic selection",
                    }),
                    cost_tracker=cost_tracker,
                    allowed_roots=[task_dir], task_dir=task_dir,
                    config=config, query=str(task_description or ""))
                call_record.update({
                    "ok": bool(outcome.ok),
                    "error": str(outcome.error or ""),
                    "backend": str(outcome.backend or ""),
                    "provider_id": str(outcome.provider_id or ""),
                    "attempts": int(outcome.attempts or 0),
                    "duration_ms": int(outcome.duration_ms or 0),
                    "invocation": str((outcome.meta or {}).get("invocation") or ""),
                })
                try:
                    from adverge import call_ledger
                    call_ledger.record_result(
                        task_id, "verify", "swarm_verifier", "global", outcome,
                        role=verifier, model=str(verifier_row.get("api_backend") or ""),
                        task_dir=task_dir)
                except Exception:  # noqa: BLE001 - accounting never masks verification
                    pass
            except Exception as exc:  # noqa: BLE001 - recorded as verifier failure
                outcome = None
                call_record["error"] = "%s: %s" % (type(exc).__name__, exc)

            if outcome is not None and outcome.ok and str(outcome.text or "").strip():
                parsed = _parse_verifier_reply(outcome.text)
                if parsed is None:
                    decision = {
                        "mode": "model", "called": True,
                        "selected_by": "none", "winner": None,
                        "verdict": "rejected", "reason":
                            "verifier returned an unparseable decision",
                        "threshold": threshold, "invalid": True,
                    }
                    call_record["ok"] = False
                    call_record["error"] = "unparseable verifier decision"
                else:
                    selected = str(parsed.get("winner") or "").strip()
                    if parsed.get("verdict") == "accepted":
                        if selected not in passing:
                            decision = {
                                "mode": "model", "called": True,
                                "selected_by": "none", "winner": selected or None,
                                "verdict": "rejected",
                                "reason": (
                                    "verifier selected %s, which is not an "
                                    "eligible passing candidate" % (selected or "nobody")),
                                "threshold": threshold, "invalid": True,
                            }
                        elif float(scored.get(selected, 0.0)) < float(threshold):
                            decision = {
                                "mode": "model", "called": True,
                                "selected_by": "model", "winner": selected,
                                "verdict": "rejected",
                                "reason": (
                                    "verifier selected %s, below the %.3f "
                                    "threshold (composite %.4f)"
                                    % (selected, float(threshold),
                                       float(scored.get(selected, 0.0)))),
                                "threshold": threshold,
                                "verifier_scores": parsed.get("scores") or {},
                            }
                        else:
                            decision = {
                                "mode": "model", "called": True,
                                "selected_by": "model", "winner": selected,
                                "verdict": "accepted",
                                "reason": str(parsed.get("reason") or ""),
                                "threshold": threshold,
                                "verifier_scores": parsed.get("scores") or {},
                            }
                    else:
                        decision = {
                            "mode": "model", "called": True,
                            "selected_by": "model", "winner": selected or None,
                            "verdict": "rejected",
                            "reason": str(parsed.get("reason") or "verifier rejected every candidate"),
                            "threshold": threshold,
                            "verifier_scores": parsed.get("scores") or {},
                        }
            else:
                error = str(call_record.get("error") or "verifier call failed")
                attempts = int(call_record.get("attempts") or 0)
                unavailable = (outcome is not None and attempts == 0 and any(
                    token in error.lower() for token in (
                        "route", "missing api key", "no provider")))
                if unavailable:
                    # Explicitly unavailable before any request: deterministic
                    # fallback is allowed and recorded as such.
                    decision = _deterministic_fallback(
                        verification, scored, passing, stage.get("winner"),
                        threshold,
                        "verifier unavailable: %s" % error)
                    decision["called"] = True
                else:
                    decision = {
                        "mode": "model", "called": True,
                        "selected_by": "none", "winner": None,
                        "verdict": "rejected",
                        "reason": "verifier call failed: %s" % error,
                        "threshold": threshold, "invalid": True,
                    }

    decision = decision or _deterministic_fallback(
        verification, scored, passing, stage.get("winner"), threshold,
        fallback_reason or "deterministic fallback")
    verdict = str(decision.get("verdict") or "rejected")
    winner = decision.get("winner")
    status = "completed" if verdict == "accepted" and bool(passing) else "failed"
    if verdict == "accepted" and not winner:
        verdict = "rejected"
        status = "failed"
    verifier_payload = {
        "agent": verifier,
        "mode": decision.get("mode") or "deterministic_fallback",
        "called": bool(decision.get("called")),
        "selected_by": decision.get("selected_by") or "",
        "verdict": verdict,
        "winner": winner,
        "scores": scored,
        "threshold": threshold,
        "gate_passed": bool(passing),
        "eligible": list(passing),
        "reason": str(decision.get("reason") or ""),
        "fallback_reason": str(decision.get("fallback_reason") or
                               (fallback_reason if decision.get("mode") == "deterministic_fallback" else "")),
        "call": call_record,
    }
    stage["winner"] = winner
    stage["status"] = status
    stage["verification_passed"] = bool(passing)
    stage["verifier"] = verifier_payload
    artifact_path = _write_artifact(task_dir, verifier_payload)
    if artifact_path:
        verifier_payload["artifact"] = artifact_path
    write_final(task_dir, task_id, "swarm_verifier", [stage], status=status)
    result = {"task_id": task_id, "mode": "swarm_verifier", "status": status,
              "generators": generators, "verifier": verifier, "plan": plan,
              "winner": winner, "verdict": verdict,
              "verification_passed": bool(passing),
              "stages": [stage], "verification": verification,
              "verifier_result": verifier_payload,
              "verifier_call": call_record}
    if artifact_path:
        result["verifier_result_path"] = artifact_path
    if status != "completed":
        result["reason"] = verifier_payload.get("reason") or "verification gate failed"
    if cost_tracker is not None:
        result["cost"] = cost_tracker.status()
    return result
