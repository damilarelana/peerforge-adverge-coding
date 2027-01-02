"""Knowledge extraction hook (Part 46) — derived facts, never invented ones."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Mapping

from adverge import timeutil


def extract_knowledge_hook(task_id: str, task_dir: Path,
                           config: Mapping[str, Any] | None = None) -> Dict[str, Any]:
    """Write one observation derived from this run's files.

    Only files that exist are read. Missing data is recorded as ``None``, not
    as a zero (Part 356: a failed read is not an empty result).
    """
    task_dir = Path(task_dir)
    observation: Dict[str, Any] = {
        "id": "obs-%s" % task_id,
        "task_id": task_id,
        "ts": timeutil.iso(),
        "category": _read_text(task_dir / "category.txt"),
        "graph": _read_json(task_dir / "execugraph.json"),
        "cost": _read_json(task_dir / "cost.json"),
        "verification": _aggregate_verification(task_dir),
    }
    out_dir = Path(__file__).resolve().parent / "observations"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / ("%s.json" % task_id)
    path.write_text(json.dumps(observation, indent=2, sort_keys=True), encoding="utf-8")
    return observation


def _read_text(path: Path):
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return None


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _aggregate_verification(task_dir: Path) -> Dict[str, Any]:
    directory = task_dir / "verification"
    if not directory.is_dir():
        return {"files": 0, "passed": 0, "observed": False}
    files = sorted(directory.glob("*.json"))
    passed = 0
    for path in files:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if payload.get("pytest") == 0 and payload.get("canary_all_failed"):
            passed += 1
    return {"files": len(files), "passed": passed, "observed": True}