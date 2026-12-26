"""Retention: prune what a run leaves behind, per repo, on purpose.

A repo accumulates a directory per run — task metadata, the event stream, the
execugraph, receipts, logs — and nothing ever removes them. On the installed
coding service that directory is `/opt/.../tasks/<uuid>/`, one per attempt,
including the attempts that blocked before doing any work.

Two classes, because they answer different questions:

    derived     regenerable. The event stream, log tails, caches, ledger and
                index files. Deleting these loses no answer that was produced.
    provenance  the record that a run existed and what it decided: task.md,
                config_receipt.json, the final deliverable. Deleting these is
                "forget this run", not cleanup, and is a separate flag.

Every destructive call is preceded by a plan: the same function, with
``apply=False``, returns exactly what would go, so a dry run and a real run can
never disagree about scope.
"""
from __future__ import annotations

import json
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, List, Mapping, Sequence

#: Files a run writes that can be regenerated or are pure working state.
DERIVED_NAMES = frozenset({
    "events.jsonl",
    "execugraph.json",
    "graph.json",
    "complexity_suggestion.json",
    "memory_context.txt",
    "category.txt",
    "session_config.json",
    "exit_conditions.yaml",
    "status.json",
    "state.json",
    "budget.json",
    "cost.json",
})
DERIVED_DIRS = ("logs", "cache", ".cache", "tmp", "__pycache__")

#: Files that are the run's own decisions and output.
PROVENANCE_NAMES = frozenset({
    "task.md",
    "config_receipt.json",
    "membership.json",
    "withdrawals.json",
    "verification.json",
})

TOMBSTONE = "prune_log.jsonl"


@dataclass
class Target:
    """One directory that could be pruned."""

    path: Path
    task_id: str
    state: str
    mtime: float
    derived: List[Path] = field(default_factory=list)
    provenance: List[Path] = field(default_factory=list)

    @property
    def derived_bytes(self) -> int:
        return _size(self.derived)

    @property
    def provenance_bytes(self) -> int:
        return _size(self.provenance)


def _size(paths: Iterable[Path]) -> int:
    total = 0
    for path in paths:
        try:
            if path.is_file():
                total += path.stat().st_size
            elif path.is_dir():
                for child in path.rglob("*"):
                    if child.is_file():
                        total += child.stat().st_size
        except OSError:
            continue
    return total


def _read_state(task_dir: Path) -> str:
    """Best-effort run state, from the files the run itself wrote."""
    for name in ("status.json", "state.json"):
        path = task_dir / name
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and isinstance(data.get("status"), str):
            return data["status"]
    # The graph marks the terminal node; a blocked run writes FINAL_OUTPUT
    # failed with blockers, so the event name is the reliable witness.
    events = task_dir / "events.jsonl"
    if events.is_file():
        try:
            lines = events.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            lines = []
        for line in reversed(lines):
            try:
                event = json.loads(line)
            except ValueError:
                continue
            name = str(event.get("type") or "")
            if name.startswith("run_"):
                return name[len("run_"):]
    return "unknown"


def scan(tasks_dir: Path, *, older_than_days: float | None = None,
         states: Sequence[str] | None = None,
         keep: int = 0) -> List[Target]:
    """Every pruneable run directory, newest first, filtered.

    ``keep`` protects the newest N runs regardless of age: the run page reads
    the newest record, so pruning everything leaves an empty product.
    """
    root = Path(tasks_dir)
    if not root.is_dir():
        return []
    wanted = {s.lower() for s in states} if states else None
    now = time.time()
    entries = [p for p in root.iterdir() if p.is_dir()]
    entries.sort(key=lambda p: _mtime(p), reverse=True)
    targets: List[Target] = []
    for index, path in enumerate(entries):
        if index < keep:
            continue
        mtime = _mtime(path)
        if older_than_days is not None and (now - mtime) < older_than_days * 86400:
            continue
        state = _read_state(path).lower()
        if wanted is not None and state not in wanted:
            continue
        target = Target(path=path, task_id=path.name, state=state, mtime=mtime)
        for child in path.iterdir():
            if child.is_dir() and child.name in DERIVED_DIRS:
                target.derived.append(child)
            elif child.is_file() and child.name in DERIVED_NAMES:
                target.derived.append(child)
            elif child.is_file() and child.name in PROVENANCE_NAMES:
                target.provenance.append(child)
        targets.append(target)
    return targets


def _mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


def plan(targets: Sequence[Target], *, include_provenance: bool = False) -> dict:
    """What a real run would remove — counts and bytes, never a side effect."""
    derived = [p for t in targets for p in t.derived]
    provenance = [p for t in targets for p in t.provenance] if include_provenance else []
    return {
        "runs": len(targets),
        "derived_files": len(derived),
        "derived_bytes": sum(t.derived_bytes for t in targets),
        "provenance_files": len(provenance),
        "provenance_bytes": sum(t.provenance_bytes for t in targets) if include_provenance else 0,
        "states": _count_by_state(targets),
        "task_ids": [t.task_id for t in targets],
    }


def _count_by_state(targets: Sequence[Target]) -> dict:
    counts: dict = {}
    for target in targets:
        counts[target.state] = counts.get(target.state, 0) + 1
    return counts


def prune(targets: Sequence[Target], *, include_provenance: bool = False,
          tasks_dir: Path | None = None, reason: str = "",
          apply: bool = True) -> dict:
    """Remove the plan's files; with ``apply=False`` this is the dry run.

    A tombstone line is appended for every run the call removed anything from,
    so a later reader sees "pruned" and not a run that vanished.
    """
    result = plan(targets, include_provenance=include_provenance)
    if not apply:
        return dict(result, applied=False)

    removed_runs: List[dict] = []
    for target in targets:
        paths = list(target.derived) + (list(target.provenance) if include_provenance else [])
        if not paths:
            continue
        removed_bytes = 0
        for path in paths:
            size = _size([path])
            try:
                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    path.unlink()
            except OSError:
                continue
            removed_bytes += size
        removed_runs.append({
            "task_id": target.task_id,
            "state": target.state,
            "bytes": removed_bytes,
            "provenance": include_provenance,
        })
        if include_provenance:
            # The directory is now empty of everything worth keeping, and an
            # empty shell reads as a corrupt run; take the shell too.
            try:
                if not any(target.path.iterdir()):
                    target.path.rmdir()
            except OSError:
                pass

    if tasks_dir is not None and removed_runs:
        line = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "runs": removed_runs,
            "reason": reason,
        }
        try:
            with (Path(tasks_dir) / TOMBSTONE).open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(line, sort_keys=True) + "\n")
        except OSError:
            pass
    return dict(result, applied=True, tombstoned=len(removed_runs))
