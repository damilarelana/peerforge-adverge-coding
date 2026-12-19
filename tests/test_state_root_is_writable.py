"""The state root must be writable by whoever runs the app.

`ADVERGE_STATE_DIR` is the explicit override. Without it the checkout is used
when writable, which keeps a developer run and the postinst-chowned service on
the tree they came from. A packaged install whose checkout is root-owned must
fall back to the XDG state root instead of failing to write a task.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from gui.backend import main as backend


def test_an_explicit_override_wins(tmp_path: Path) -> None:
    chosen = backend._pick_state_root(str(tmp_path / "explicit"), tmp_path, tmp_path / "xdg")
    assert chosen == tmp_path / "explicit"


def test_a_writable_checkout_is_used(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    assert backend._pick_state_root(None, repo, tmp_path / "xdg") == repo


def test_a_root_owned_checkout_falls_back_to_xdg(tmp_path: Path) -> None:
    repo = tmp_path / "readonly"
    repo.mkdir()
    os.chmod(repo, 0o555)
    try:
        if os.access(repo, os.W_OK):
            pytest.skip("this filesystem ignores directory permissions (running as root?)")
        xdg = tmp_path / "xdg"
        assert backend._pick_state_root(None, repo, xdg) == xdg
    finally:
        os.chmod(repo, 0o755)


def test_the_probe_leaves_nothing_behind(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    backend._pick_state_root(None, repo, tmp_path / "xdg")
    assert list(repo.iterdir()) == []


def test_the_state_directory_follows_the_resolved_root(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("ADVERGE_STATE_DIR", raising=False)
    monkeypatch.setattr(backend, "STATE_ROOT", tmp_path / "root")
    assert backend._state_dir() == tmp_path / "root" / "ledger"
    assert backend._state_dir().is_dir()


def test_an_override_set_after_import_still_wins(monkeypatch, tmp_path: Path) -> None:
    """`ADVERGE_STATE_DIR` names the directory itself, and a test may set it late."""
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "late"))
    assert backend._state_dir() == tmp_path / "late"
