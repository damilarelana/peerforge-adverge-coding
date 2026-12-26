"""Installed coding config saves use a writable seeded overlay."""
from __future__ import annotations

import json
from pathlib import Path

from adverge import config_loader


def test_readonly_package_config_uses_writable_state_overlay(tmp_path, monkeypatch):
    packaged = tmp_path / "pkg" / "config.json"
    packaged.parent.mkdir(parents=True)
    packaged.write_text(json.dumps({"mode": "swarm_solo", "modes": {"swarm_solo": {}}}),
                        encoding="utf-8")
    packaged.chmod(0o444)
    state = tmp_path / "state"
    monkeypatch.setattr(config_loader, "DEFAULT_CONFIG_PATH", packaged)
    monkeypatch.delenv("ADVERGE_CONFIG", raising=False)
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(state))
    real_access = config_loader.os.access
    monkeypatch.setattr(
        config_loader.os, "access",
        lambda path, mode, *a, **k: False if str(path).startswith(str(packaged.parent))
        else real_access(path, mode, *a, **k),
    )

    first = config_loader.config_path()
    second = config_loader.config_path()

    assert first == state / "config.json"
    assert second == first
    assert json.loads(first.read_text(encoding="utf-8"))["mode"] == "swarm_solo"
    assert (first.stat().st_mode & 0o777) == 0o600


def test_explicit_env_still_wins(tmp_path, monkeypatch):
    target = tmp_path / "explicit.json"
    monkeypatch.setenv("ADVERGE_CONFIG", str(target))
    assert config_loader.config_path() == target
