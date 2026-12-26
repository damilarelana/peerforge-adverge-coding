"""Research status aggregation for the service and UI (Part 361).

Reads only artifacts the research layer wrote. A missing session or budget file
is reported as absent, not as zero. No value is computed from a file that could
not be read.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from adverge.eval import wavefunction_bench
from adverge.microarch import budget_meter, target_metrics
from adverge.retrieval import compounding, eval_rigor


def _root(root: Path | str | None) -> Path:
    return Path(root) if root is not None else Path(__file__).resolve().parents[2]


def latest_task(root: Path | str | None = None) -> Optional[str]:
    base = _root(root) / "tasks"
    if not base.is_dir():
        return None
    candidates = sorted(
        (path.parent.parent.name for path in base.glob("*/research/wavefunction_bench.jsonl")),
        key=lambda name: (base / name).stat().st_mtime if (base / name).exists() else 0,
        reverse=True,
    )
    return candidates[0] if candidates else None


def _read_json(path: Path) -> Optional[Dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def build_status(task_id: Optional[str] = None,
                 root: Path | str | None = None,
                 config: Optional[Dict] = None) -> Dict:
    base = _root(root)
    config = config or {}
    retrieval = config.get("retrieval") or {}
    task = task_id or latest_task(base)
    if not task:
        return {
            "observed": False,
            "task_id": None,
            "phase": "absent",
            "stage": "none",
            "corrupt_rows": [],
            "locked": False,
            "resumable": False,
            "session": None,
            "sources": 0,
            "records": 0,
            "eigenstates": [],
            "budget": None,
            "targets": [],
            "magero": None,
            "observatory": {"patterns": 0, "adapters": []},
            "blind_spots": {"count": 0, "regions": []},
            "eval": {"enabled": bool((retrieval.get("eval") or {}).get("enabled")),
                     "status": "not_configured", "report": None},
            "note": "No research session has been recorded.",
        }

    eigenstates = wavefunction_bench.get_eigenstates(task, root=base)
    corrupt = wavefunction_bench.corrupt_rows(task, root=base)
    budget_config = retrieval.get("budget") or {}
    meter = budget_meter.get_meter(
        task,
        envelope_usd=float(budget_config.get("max_cost_usd", 0.50)),
        root=base,
    )
    budget = meter.snapshot()
    targets = [row.to_dict() for row in
               target_metrics.get_state(task, retrieval, root=base)]

    comp = retrieval.get("compounding") or {}
    magero_cfg = comp.get("magero") or {}
    magero_state = _read_json(base / str(magero_cfg.get(
        "state_path", "ledger/research/magero_state.json")))
    if magero_state is None:
        magero = {"phase": "absent", "sessions_since_rotate": None,
                  "degraded": False}
    else:
        magero = {
            "phase": magero_state.get("phase", "blind"),
            "sessions_since_rotate": magero_state.get("sessions_since_rotate"),
            "degraded": bool(magero_cfg.get("degraded", False)),
        }

    obs_cfg = comp.get("observatory") or {}
    observatory = compounding.ResearchObservatory(
        base / str(obs_cfg.get("data_dir", "ledger/research/observatory")),
        min_samples=int(obs_cfg.get("min_samples", 5)))
    patterns = observatory.patterns_for(k=10)

    atlas_cfg = comp.get("blind_spots") or {}
    atlas_dir = base / str(atlas_cfg.get(
        "data_dir", "ledger/research/blind_spots"))
    regions: List[Dict] = []
    for path in sorted(atlas_dir.glob("*.json")):
        row = _read_json(path)
        if row is not None:
            regions.append(row)

    eval_cfg = retrieval.get("eval") or {}
    eval_status = {"enabled": bool(eval_cfg.get("enabled", False)),
                   "status": "disabled", "report": None,
                   "ci_method": eval_cfg.get("ci_method",
                                             "binomial_standard_error")}
    if eval_cfg.get("enabled"):
        path = eval_cfg.get("eval_set_path")
        if not path:
            eval_status["status"] = "not_configured"
        else:
            try:
                rows = eval_rigor.load_eval_set(base / str(path))
            except (OSError, ValueError) as exc:
                eval_status["status"] = "error"
                eval_status["error"] = str(exc)
            else:
                eval_status["rows"] = len(rows)
                retrieved = _read_json(base / "tasks" / task / "research"
                                       / "retrieved.json")
                ids = (retrieved or {}).get("ids") if isinstance(retrieved, dict) \
                    else None
                if isinstance(ids, list):
                    report = eval_rigor.build_report(
                        rows, [str(value) for value in ids],
                        int(eval_cfg.get("min_n_for_ci", 10)))
                    eval_status["status"] = ("complete"
                                             if eval_rigor.report_complete(report)
                                             else "incomplete")
                    eval_status["report"] = report
                else:
                    # No retrieved-id set means no denominator. Reporting a
                    # recall here would be inventing the numerator.
                    eval_status["status"] = "loaded_no_retrieval"

    phase = eigenstates[-1].get("phase") if eigenstates else "absent"
    locked = (base / "tasks" / task / "research" / ".lock").exists()
    session_state = _read_json(base / "tasks" / task / "research"
                               / "session_state.json")
    resumable = bool(isinstance(session_state, dict)
                     and session_state.get("status") == "halted")
    if corrupt:
        phase = "corrupt_session"
    elif locked:
        phase = "locked"
    elif resumable:
        phase = "halted"
    stage = (eigenstates[-1].get("stage") if eigenstates else None) or "none"
    sources = _read_json(base / "tasks" / task / "research" / "sources.json")
    source_count = len(sources.get("records") or []) if isinstance(sources, dict) else 0
    return {
        "observed": bool(eigenstates) or budget.get("measured", False),
        "task_id": task,
        "phase": phase,
        "stage": stage,
        "corrupt_rows": corrupt,
        "locked": locked,
        "resumable": resumable,
        "session": session_state,
        "sources": source_count,
        "records": len(eigenstates),
        "eigenstates": eigenstates,
        "budget": budget,
        "targets": targets,
        "magero": magero,
        "observatory": {"patterns": len(patterns), "adapters": patterns},
        "blind_spots": {"count": len(regions), "regions": regions},
        "eval": eval_status,
        "note": ("corrupt_session: %d malformed research record line(s); "
                 "the session is halted until the file is repaired"
                 % len(corrupt)) if corrupt else (
                 "locked: another research writer holds this task" if locked else (
                 "halted: resume available (%s)"
                 % ((session_state or {}).get("reason") or "adapter failure")
                 if resumable else (
                 "" if eigenstates else
                 "Research artifacts are absent; no value is inferred."))),
    }


__all__ = ["build_status", "latest_task"]
