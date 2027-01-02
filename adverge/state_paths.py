"""Resolve writable state locations without writing into the installed tree.

A packaged service sets ``ADVERGE_STATE_DIR`` to the user/service state root;
a developer checkout without the variable keeps the historical relative
locations.  Every writable runtime directory goes through these helpers so an
installed ``/opt`` payload stays read-only.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

STATE_ENV = "ADVERGE_STATE_DIR"
LEDGER_ENV = "ADVERGE_LEDGER_DIR"
SERVICE_MARKER = "ADVERGE_USE_STATE_ROOT"


def _installed() -> bool:
    try:
        return str(Path(__file__).resolve()).startswith("/opt/peerforge-adverge-coding/")
    except OSError:
        return False


def _default_state_dir() -> Path:
    base = os.environ.get("XDG_STATE_HOME", "").strip()
    root = Path(base).expanduser() if base else Path.home() / ".local" / "state"
    return root / "peerforge-adverge-coding"


def uses_state_root() -> bool:
    """Installed payloads and systemd services write under ADVERGE_STATE_DIR.

    A developer checkout or a test that merely sets ADVERGE_STATE_DIR for
    provider state keeps its historical cwd-relative paths.
    """
    return _installed() or os.environ.get(SERVICE_MARKER) == "1"


def state_dir() -> Optional[Path]:
    if not uses_state_root():
        return None
    raw = os.environ.get(STATE_ENV, "").strip()
    return Path(raw).expanduser() if raw else _default_state_dir()


def state_subdir(name: str, default: Path | str) -> Path:
    root = state_dir()
    return (root / name) if root else Path(default)


def tasks_dir(default: Path | str = "tasks") -> Path:
    return state_subdir("tasks", default)


def ledger_dir(default: Path | str = "ledger") -> Path:
    override = os.environ.get(LEDGER_ENV, "").strip()
    if override:
        return Path(override).expanduser()
    return state_subdir("ledger", default)


def knowledge_dir(default: Path | str = "adverge/knowledge") -> Path:
    return state_subdir("knowledge", default)


def memory_dir(default: Path | str = "adverge/memory") -> Path:
    return state_subdir("memory", default)
