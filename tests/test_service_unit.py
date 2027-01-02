"""Service naming and install contract (deploy/).

Several PeerForge-derived engines share a host and all default to port 8765.
A shared unit name makes `systemctl restart` ambiguous; a shared port makes the
second daemon fail to bind. These tests pin both.
"""
from __future__ import annotations

def _repo_root():
    """The application root: the directory that holds the suite and the code.

    Before the four-root move the checkout root and the application root were the
    same directory, so a module could name either and stay correct. They are now
    different: this returns `development/code`, which is where `adverge/`, `gui/`,
    `scripts/` and `tests/` live. A path that belongs to the repository root
    (`design/`, `.github/`, `README.md`, `releases/`) resolves through `CHECKOUT`.
    """
    _Path = __import__("pathlib").Path
    _file = _Path(__file__).resolve()
    for _candidate in _file.parents:
        if (_candidate / "pytest.ini").is_file() and (_candidate / "tests").is_dir():
            return _candidate
    return _file.parents[1]



import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = _repo_root()
UNIT = ROOT / "deploy" / "peerforge.service"
INSTALLER = ROOT / "deploy" / "install-service.sh"


def test_unit_is_named_for_the_codebase_and_uses_env_bind():
    text = UNIT.read_text(encoding="utf-8")
    assert "Coding engine" in text
    assert "Environment=ADVERGE_PORT=" in text
    assert "Environment=ADVERGE_HOST=" in text
    assert "-m adverge.cli serve" in text
    assert "--port ${ADVERGE_PORT}" in text
    # A hard-coded port in ExecStart would make the environment useless.
    assert "serve --host localhost --port 8765" not in text
    # Keys never live in the unit.
    assert "DEEPSEEK_API_KEY=" not in text


def test_installer_is_executable_and_refuses_the_ambiguous_name():
    assert os.access(INSTALLER, os.X_OK)
    result = subprocess.run([str(INSTALLER), "--name", "peerforge", "--print-unit"],
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 2
    assert "ambiguous name" in result.stderr
    legacy = subprocess.run([str(INSTALLER), "--name", "peerforge-adverge",
                             "--print-unit"], capture_output=True, text=True, timeout=60)
    assert legacy.returncode == 2


def test_print_unit_substitutes_this_tree_and_port():
    # Pick a port that is actually free: the installer refuses a bound port, so a
    # fixed number would make this test depend on whatever else runs on the host.
    import socket

    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    free_port = probe.getsockname()[1]
    probe.close()
    result = subprocess.run([str(INSTALLER), "--print-unit", "--port", str(free_port),
                             "--host", "127.0.0.1"],
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    text = result.stdout
    assert "WorkingDirectory=%s" % ROOT in text
    assert "Environment=ADVERGE_PORT=%d" % free_port in text
    assert "Environment=ADVERGE_HOST=127.0.0.1" in text
    assert "ReadWritePaths=/var/lib/peerforge-adverge-coding" in text
    assert "ReadWritePaths=%s/tasks" % ROOT not in text
    assert "User=" in text and "Group=" in text


def test_installer_rejects_a_port_outside_the_range():
    result = subprocess.run([str(INSTALLER), "--print-unit", "--port", "99999"],
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 2
    assert "port must be between" in result.stderr


def test_serve_bind_precedence(monkeypatch):
    from adverge.cli import resolve_bind

    monkeypatch.delenv("ADVERGE_PORT", raising=False)
    monkeypatch.delenv("ADVERGE_HOST", raising=False)
    assert resolve_bind(None, None) == ("localhost", 8765)
    monkeypatch.setenv("ADVERGE_PORT", "8766")
    monkeypatch.setenv("ADVERGE_HOST", "127.0.0.1")
    assert resolve_bind(None, None) == ("127.0.0.1", 8766)
    assert resolve_bind("0.0.0.0", 9000) == ("0.0.0.0", 9000)
    monkeypatch.setenv("ADVERGE_PORT", "not-a-port")
    with pytest.raises(SystemExit):
        resolve_bind(None, None)


def test_unit_does_not_use_the_old_shared_names():
    text = UNIT.read_text(encoding="utf-8")
    # The old names may be mentioned in the rationale comment, but never as a
    # unit identity or an install target.
    assert "WantedBy=multi-user.target" in text
    assert "Alias=peerforge.service" not in text
    assert "Alias=peerforge-adverge.service" not in text


def _fake_systemctl(tmp_path: Path) -> Path:
    """A systemctl stub that reports one active peerforge engine on 8765."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    script = bin_dir / "systemctl"
    script.write_text(
        "#!/usr/bin/env bash\n"
        "case \"$1\" in\n"
        "  list-unit-files) echo 'peerforge-adverge-research.service enabled enabled' ;;\n"
        "  list-units) echo 'peerforge-adverge-research.service loaded active running' ;;\n"
        "  show) echo '{ path=/usr/bin/peerforge ; argv[]=/usr/bin/peerforge serve --headless }' ;;\n"
        "  *) exit 0 ;;\n"
        "esac\n",
        encoding="utf-8")
    script.chmod(0o755)
    (bin_dir / "ss").write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
    (bin_dir / "ss").chmod(0o755)
    return bin_dir


def test_a_configured_default_port_counts_as_a_conflict(tmp_path):
    """`systemctl is-active` can say active while `ss` shows no socket.

    The research console on this host is exactly that: its command still
    defaults to 8765, so installing here would race it later.
    """
    env = dict(os.environ, PATH="%s:%s" % (_fake_systemctl(tmp_path), os.environ["PATH"]))
    result = subprocess.run([str(INSTALLER), "--dry-run"],
                            capture_output=True, text=True, timeout=60, env=env)
    assert result.returncode == 2
    assert "claims it by default" in result.stderr
    assert "peerforge-adverge-research" in result.stderr
    moved = subprocess.run([str(INSTALLER), "--dry-run", "--port", "8766"],
                           capture_output=True, text=True, timeout=60, env=env)
    assert moved.returncode == 0, moved.stderr
    assert "port: 8766" in moved.stdout
