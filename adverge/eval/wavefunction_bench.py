"""WavefunctionBench-style research eigenstate records (Part 361).

Each research invocation emits one deterministic JSONL record carrying the
task, invocation, phase, budget residual, target delta, and a provenance hash.
The hash is recomputable from the canonical JSON, so replay is idempotent.

Stdlib only. No placeholders.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional


def compute_provenance_hash(record: Dict) -> str:
    canonical = json.dumps(record, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


@dataclass
class PsiEigenstate:
    task_id: str
    invocation_id: str
    phase: str
    stage: str = "none"
    timestamp: float = field(default_factory=time.time)
    budget_residual_usd: Optional[float] = None
    target_metric_delta: Optional[float] = None
    provenance_hash: str = ""
    detail: Dict = field(default_factory=dict)

    def to_dict(self) -> Dict:
        payload = asdict(self)
        if not payload["provenance_hash"]:
            payload.pop("provenance_hash", None)
            payload["provenance_hash"] = compute_provenance_hash(payload)
        return payload


def _root(root: Path | str | None) -> Path:
    return Path(root) if root is not None else Path(__file__).resolve().parents[2]


def _path(task_id: str, root: Path | str | None) -> Path:
    return _root(root) / "tasks" / task_id / "research" / "wavefunction_bench.jsonl"


def record(state: PsiEigenstate, root: Path | str | None = None) -> Dict:
    payload = state.to_dict()
    path = _path(state.task_id, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, sort_keys=True) + "\n")
    return payload


def get_eigenstates(task_id: str, root: Path | str | None = None) -> List[Dict]:
    path = _path(task_id, root)
    out: List[Dict] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out


def corrupt_rows(task_id: str, root: Path | str | None = None) -> List[Dict]:
    """Return one entry per malformed line, instead of dropping it silently.

    A truncated append is a corrupt session, not an empty one (E227). The
    caller decides whether to halt; this function only reports the facts.
    """
    path = _path(task_id, root)
    out: List[Dict] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for number, line in enumerate(lines, 1):
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError as exc:
            out.append({"line": number, "reason": "invalid_json", "detail": str(exc)})
            continue
        if not isinstance(row, dict):
            out.append({"line": number, "reason": "not_an_object",
                        "detail": type(row).__name__})
    return out


def new_invocation_id() -> str:
    return uuid.uuid4().hex


def replay(task_id: str, root: Path | str | None = None) -> Dict:
    rows = get_eigenstates(task_id, root)
    results = []
    for row in rows:
        expected = row.get("provenance_hash")
        payload = {k: v for k, v in row.items() if k != "provenance_hash"}
        actual = compute_provenance_hash(payload)
        results.append({"invocation_id": row.get("invocation_id"),
                        "expected": expected, "actual": actual,
                        "ok": expected == actual})
    return {"task_id": task_id, "rows": len(rows), "ok": all(
        row["ok"] for row in results), "results": results}


__all__ = ["PsiEigenstate", "compute_provenance_hash", "record",
           "get_eigenstates", "corrupt_rows", "new_invocation_id", "replay"]
