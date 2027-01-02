"""Data-clean manager wiring for the coding console."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from adverge.data_clean import DataCleanManager, serve_request

CODE_ROOT = Path(__file__).resolve().parents[2]


def _run(args, cwd=CODE_ROOT, timeout=300, env=None):
    merged = dict(os.environ)
    merged.update(env or {})
    proc = subprocess.run(args, capture_output=True, text=True, timeout=timeout, cwd=str(cwd), env=merged)
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout or f"exit {proc.returncode}").strip()[:500])
    try:
        return json.loads(proc.stdout)
    except ValueError:
        return {"output": (proc.stdout or "").strip()[:2000]}


def _prune_unneeded_args(params, apply=False):
    args = [sys.executable, str(CODE_ROOT / "scripts" / "prune_unneeded.py"),
            "--before", str(params.get("before") or ""),
            "--after", str(params.get("after") or ""),
            "--strategy", str(params.get("strategy") or "oracle-prune"),
            "--test-cmd", str(params.get("test_cmd") or ""), "--json"]
    if apply:
        args.append("--apply")
    return args


def _actions(state_root=None):
    prune_script = CODE_ROOT / "scripts" / "prune_unneeded.py"
    retention_env = None
    if state_root is not None:
        retention_env = {"ADVERGE_USE_STATE_ROOT": "1", "ADVERGE_STATE_DIR": str(Path(state_root))}

    def prune_preview(p):
        if not p.get("before") or not p.get("after"):
            raise ValueError("before and after directories are required")
        return _run(_prune_unneeded_args(p))

    def retention_args(p, apply=False):
        args = [sys.executable, "-m", "adverge.cli", "prune", "--json",
                "--keep", str(int(p.get("keep", 3) or 0))]
        if p.get("older_than") not in (None, ""):
            args += ["--older-than", str(float(p.get("older_than")))]
        if p.get("state"):
            args += ["--state", str(p.get("state"))]
        if p.get("include_provenance"):
            args.append("--include-provenance")
        if apply:
            args.append("--yes")
            if p.get("reason"):
                args += ["--reason", str(p.get("reason"))]
        return args

    return [
        {
            "id": "prune-unneeded", "label": "Candidate patch pruning",
            "description": "Measure and drop unjustified code-change units via scripts/prune_unneeded.py.",
            "confirm": "APPLY", "danger": True,
            "available": lambda: {"available": prune_script.is_file(), "reason": "" if prune_script.is_file() else "scripts/prune_unneeded.py missing"},
            "fields": [
                {"name": "before", "label": "Before directory", "type": "text", "default": ""},
                {"name": "after", "label": "After directory", "type": "text", "default": ""},
                {"name": "strategy", "label": "Strategy", "type": "text", "default": "oracle-prune"},
                {"name": "test_cmd", "label": "Test command", "type": "text", "default": ""},
            ],
            "preview": prune_preview,
            "apply": lambda p: _run(_prune_unneeded_args(p, apply=True)),
        },
        {
            "id": "retention", "label": "Legacy retention sweep",
            "description": "Prune run records via adverge.cli prune; provenance only when explicitly selected.",
            "confirm": "DELETE", "danger": True,
            "available": lambda: {"available": True, "reason": ""},
            "fields": [
                {"name": "older_than", "label": "Older than (days)", "type": "number", "default": 7},
                {"name": "keep", "label": "Keep newest", "type": "number", "default": 3},
                {"name": "state", "label": "States (comma-separated)", "type": "text", "default": ""},
                {"name": "include_provenance", "label": "Include provenance", "type": "checkbox", "default": False},
            ],
            "preview": lambda p: _run(retention_args(p), env=retention_env),
            "apply": lambda p: _run(retention_args(p, apply=True), env=retention_env),
        },
    ]


def manager(state_root: Path) -> DataCleanManager:
    root = Path(state_root)
    categories = [
        {"id": "runs", "label": "Run records", "root": root / "tasks",
         "description": "Task directories, diffs, ledgers and final run outputs."},
        {"id": "results", "label": "Result exports", "root": root / "results",
         "description": "Generated result and report files."},
        {"id": "logs", "label": "Run logs", "root": root / "logs",
         "description": "Local server, agent and task log files."},
        {"id": "cache", "label": "Cache & scratch", "root": root / "cache",
         "description": "Temporary caches and prepared prompts."},
        {"id": "artifacts", "label": "Artifacts", "root": root / "artifacts",
         "description": "Saved artifacts and intermediate outputs."},
        {"id": "literature", "label": "Literature records", "root": root / "literature",
         "description": "Saved citation audits and dataset curation runs."},
        {"id": "ledger", "label": "Ledger", "root": root / "ledger",
         "description": "Recorded task ledger and run history."},
    ]
    return DataCleanManager(root / "data-clean", categories, repo="coding", actions=_actions(root))


def handle(state_root: Path, method: str, path: str, payload=None):
    return serve_request(manager(state_root), method, path, payload)
