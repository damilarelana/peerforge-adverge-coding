"""Owning-stage adapter for the coding pipeline's automatic gate repair.

The final artifact is owned by the REVISE stage of the AC loop. This adapter
re-enters that stage with the original stage output and structured gate
tickets mapped to the REVISE phase's objections; the gate repair controller
owns routing, lineage, validation and best-revision restoration.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Mapping

OWNING_STAGE = "revise"
REPAIR_MODE = "revise_stage_reentry"
STAGE_MAP = {
    "dataset": "revise",
    "references": "revise",
    "integrity_screen": "revise",
    "claims": "revise",
}


def contract_text(task_description: str = "") -> str:
    path = Path(__file__).resolve().parents[1] / "contracts" / "revise.md"
    try:
        text = path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        text = ""
    return text or str(task_description or "")


def accepts_artifact(path: Path, result: Mapping[str, Any], base: Path) -> bool:
    name = Path(path).name
    if name in {"adversarial_review.md", "adversarial_review.json", "result.json"}:
        return False
    try:
        return Path(path).resolve().is_relative_to(base)
    except (OSError, ValueError):
        return False


def upstream(task_description: str, result: Mapping[str, Any],
             task_dir: Path) -> Dict[str, Any]:
    return {
        "task": str(task_description or ""),
        "mode": str(result.get("mode") or ""),
        "producer": str(result.get("producer") or result.get("winner") or ""),
        "verification": result.get("verification") or result.get("verification_result") or {},
    }


def _agent(config: Mapping[str, Any], result: Mapping[str, Any]):
    agents = [row for row in (config.get("agents") or []) if isinstance(row, Mapping)
              and row.get("enabled", True) is not False]
    wanted = str(result.get("producer") or result.get("winner") or "")
    for row in agents:
        if wanted and str(row.get("id")) == wanted:
            return dict(row), wanted
    if agents:
        row = dict(agents[0])
        return row, str(row.get("id") or "repair-agent")
    return {"id": "repair-agent", "harness": "repair-agent"}, "repair-agent"


def _severity(value: Any) -> str:
    level = str(value or "").strip().lower()
    return level if level in {"critical", "high", "medium", "low"} else "high"


def _objections(tickets: List[Mapping[str, Any]], agent_id: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for index, ticket in enumerate(tickets, start=1):
        title = str(ticket.get("title") or "adversarial finding")
        clause = str(ticket.get("clause") or "")
        remediation = str(ticket.get("remediation") or "")
        evidence = str(ticket.get("evidence") or "")
        detail = title
        if clause:
            detail += " (contract: %s)" % clause
        if evidence:
            detail += " Evidence: %s" % evidence
        if remediation:
            detail += " Suggested fix: %s" % remediation
        rows.append({
            "id": str(ticket.get("id") or "GATE-%d" % index),
            "severity": _severity(ticket.get("severity")),
            "target_agent": agent_id,
            "lens": str(ticket.get("category") or "gate"),
            "evidence": evidence or title,
            "suggestion": detail,
        })
    return rows


def revise_stage(packet: Mapping[str, Any], context: Mapping[str, Any]) -> str:
    """Re-enter the coding REVISE stage with the option-1 packet."""
    from adverge.phases import model_revise

    original = str(packet.get("original_output") or "")
    config = context.get("config") or {}
    result = context.get("result") or {}
    task_dir = Path(context.get("task_dir") or ".")
    agent, agent_id = _agent(config, result)
    objections = _objections(list(packet.get("tickets") or []), agent_id)
    if not objections:
        return original
    revised = model_revise.revise(
        str(context.get("task_id") or task_dir.name),
        {agent_id: original},
        {"gate": objections},
        0,
        int(packet.get("revision") or 1),
        config,
        base=task_dir.parent,
        mode="swarm_convergence",
        mode_source="gate",
        task_dir=task_dir,
    )
    text = ""
    if isinstance(revised, Mapping):
        text = str(revised.get(agent_id)
                   or next(iter(revised.values()), "") or "")
    elif revised is not None:
        text = str(revised)
    return text if text.strip() else original
