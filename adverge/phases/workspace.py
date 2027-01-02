"""Per-agent workspace discipline (Part 3.8, IB-1..IB-5).

One directory per (stage, round, agent). Generation workspaces are mode 0700;
critique can read peers but writes only its own objections; revision cannot see
peer revisions. Paths are validated against the task root before use.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from adverge.state_paths import tasks_dir
from typing import Iterable

from adverge.isolation import enforce_workspace_permissions

DRAFT_FILE = "draft.md"
REVISED_FILE = "revised.md"


def task_root(task_id: str, base: Path | None = None) -> Path:
    return (Path(base) if base else tasks_dir()) / task_id


def round_root(task_id: str, stage: int, round_num: int, *,
               base: Path | None = None) -> Path:
    return task_root(task_id, base) / "work" / ("s%d" % stage) / ("r%d" % round_num)


def agent_workspace(task_id: str, stage: int, round_num: int, agent_id: str, *,
                    base: Path | None = None) -> Path:
    root = round_root(task_id, stage, round_num, base=base)
    path = root / _safe(agent_id)
    enforce_workspace_permissions(path, 0o700, allowed_roots=[root])
    return path


def critique_workspace(task_id: str, stage: int, round_num: int, critic: str, *,
                       base: Path | None = None) -> Path:
    root = round_root(task_id, stage, round_num, base=base)
    path = root / ("critique_" + _safe(critic))
    enforce_workspace_permissions(path, 0o700, allowed_roots=[root])
    return path


def _safe(value: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in str(value))[:80]


def write_draft(workspace: Path, text: str, *, revised: bool = False) -> Path:
    path = Path(workspace) / (REVISED_FILE if revised else DRAFT_FILE)
    path.write_text(text, encoding="utf-8")
    return path


def read_drafts(task_id: str, stage: int, round_num: int, agent_ids: Iterable[str], *,
                base: Path | None = None) -> dict[str, str]:
    drafts: dict[str, str] = {}
    for agent_id in agent_ids:
        ws = agent_workspace(task_id, stage, round_num, agent_id, base=base)
        for name in (REVISED_FILE, DRAFT_FILE):
            path = ws / name
            if path.exists():
                drafts[agent_id] = path.read_text(encoding="utf-8")
                break
    return drafts


def clear_round(task_id: str, stage: int, round_num: int, *,
                base: Path | None = None) -> None:
    """Remove one round's workspaces (CAN-3: no stale canaries survive)."""
    root = round_root(task_id, stage, round_num, base=base)
    if root.exists():
        shutil.rmtree(root)