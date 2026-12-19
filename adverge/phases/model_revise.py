"""Mode-aware model revision for the coding pipeline.

The deterministic mechanical revise remains the fallback. In live mode, each
agent is asked to revise its own draft against the blocking objections; a
response without a valid implementation/test block falls back to the
deterministic revision.
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping

from adverge.phases.generate import extract_blocks, render_draft
from adverge.phases.revise import revise_draft
from adverge.phases.workspace import agent_workspace, write_draft


def _prompt(agent_id: str, draft: str, objections: List[Mapping[str, Any]]) -> str:
    """The revision prompt, with every peer word treated as data.

    A critic's `evidence`/`suggestion` is another model's output. It used to
    enter this prompt raw, so one critic could address the reviser through an
    objection. `neutralise` demotes a structural marker and strips invisible
    format characters; the draft is quoted the same way because it is also
    untrusted text from a prior turn.
    """
    from adverge.integrity import harness_trust
    from adverge.runner import context_plan

    bounded_draft, _facts = context_plan.bound_text(draft, max_chars=12000,
                                                    label="draft")
    rows = "\n".join(
        "- [%s] %s: %s" % (
            harness_trust.neutralise(str(o.get("severity") or "")),
            harness_trust.neutralise(str(o.get("lens") or "")),
            harness_trust.neutralise(
                str(o.get("suggestion") or o.get("evidence") or "")[:400]))
        for o in list(objections)[:20])
    return (
        "Revise the draft for %s. Address every high/medium objection. Do not "
        "invent features. Return the complete draft with one ```python block and "
        "one ```python-tests block.\n\nObjections:\n%s\n\nDraft:\n```\n%s\n```"
        % (harness_trust.safe_component(agent_id), rows or "(none)",
           harness_trust.neutralise(bounded_draft)))


def revise(task_id: str, drafts: Mapping[str, str],
           by_critic: Mapping[str, List[Mapping[str, Any]]], stage: int,
           round_num: int, config: Mapping[str, Any], *, base=None,
           mode: str = "", mode_source: str = "global",
           task_dir=None) -> Dict[str, str]:
    from adverge.phases.agent_spawner import agent_mode, spawn_agent

    revised: Dict[str, str] = {}
    for agent_id, draft in drafts.items():
        targeted = [o for rows in by_critic.values() for o in rows
                    if o.get("target_agent") == agent_id
                    and o.get("severity") in ("high", "medium")]
        fallback = revise_draft(draft, targeted, agent_id=agent_id,
                                stage=stage, round_num=round_num)
        text = fallback
        if agent_mode() == "http" and targeted:
            agent = next((row for row in config.get("agents", [])
                          if str(row.get("id")) == agent_id), {"id": agent_id})
            ws = agent_workspace(task_id, stage, round_num, agent_id, base=base)
            result = spawn_agent(
                agent, "REVISE", _prompt(agent_id, draft, targeted),
                workspace=ws, task_id=task_id, prepared_text=fallback,
                allowed_roots=[ws.parent])
            try:
                from adverge import call_ledger
                call_ledger.record_result(
                    task_id, "revise", mode or "swarm_convergence",
                    mode_source, result, role=agent_id,
                    model=str(agent.get("model") or ""), task_dir=task_dir)
            except Exception:  # noqa: BLE001 - accounting never masks a revision
                pass
            if result.ok and result.text.strip():
                impl, tests = extract_blocks(result.text)
                if impl and tests:
                    text = render_draft(agent_id, stage, round_num,
                                        "\n".join(impl), "\n".join(tests))
        ws = agent_workspace(task_id, stage, round_num, agent_id, base=base)
        write_draft(ws, text, revised=True)
        revised[agent_id] = text
    return revised
