"""Part 431: TUI-first canonical launcher and desktop-icon contract.

All tests are deterministic and isolated: no systemd, no installed service,
no real network, no live user data. Service autostart is exercised with a fake
Popen/health boundary, while the actual wrapper/desktop packaging templates are
checked from source.
"""
from __future__ import annotations

import io
import os
import stat
import sys
from pathlib import Path

import pytest

from adverge import launcher as L

ROOT = Path(__file__).resolve().parents[1]
CHECKOUT = ROOT.parent.parent


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch, tmp_path):
    state = tmp_path / "state"
    cache = tmp_path / "cache"
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    monkeypatch.setenv("XDG_CACHE_HOME", str(cache))
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(state / "peerforge-adverge-coding"))
    monkeypatch.setenv("PEERFORGE_CODING_ENV_FILE", str(tmp_path / "absent.env"))
    for name in ("ADVERGE_PORT", "ADVERGE_HOST", "ADVERGE_API_KEY",
                 "PEERFORGE_BACKEND_PYTHON", "PEERFORGE_GUI_LAUNCHER",
                 "PEERFORGE_TRUST_PLANE_READ_ONLY", "PEERFORGE_LAUNCHER_READY_TIMEOUT"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def _healthy(api_base: str = "http://127.0.0.1:8765/api/v3") -> dict:
    return {"ok": True, "url": api_base + "/health", "status": "healthy",
            "version": "9.10", "detail": "healthy", "payload": {}}


def _unhealthy(api_base: str = "http://127.0.0.1:8765/api/v3") -> dict:
    return {"ok": False, "url": api_base + "/health", "status": "",
            "version": "-", "detail": "connection refused", "payload": {}}


def _desktop_values(path: Path) -> dict:
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    return values


# ------------------------------------------------------------------ basics


def test_help_and_version_are_plain_and_cover_the_contract(capsys):
    assert L.main(["--help"]) == 0
    out = capsys.readouterr().out
    assert "\x1b" not in out
    for token in ("--tui", "--gui", "--web", "--serve", "--service", "--no-start",
                  "--doctor", "--once", "--help", "--version", "coding"):
        assert token in out, token
    assert L.main(["--version"]) == 0
    version_out = capsys.readouterr().out
    assert L.version() in version_out
    assert "\x1b" not in version_out


def test_non_tty_no_args_prints_usage_error_without_ansi_or_start(
        monkeypatch, capsys):
    called = []
    monkeypatch.setattr(L, "start_or_reuse_service",
                        lambda *a, **k: called.append("start"))
    monkeypatch.setattr(L, "_execute", lambda *a, **k: called.append("exec"))
    monkeypatch.setattr(sys, "stdin", io.StringIO())
    monkeypatch.setattr(sys, "stdout", io.StringIO())
    assert L.main([]) == 2
    captured = capsys.readouterr()
    assert "usage:" in captured.err
    assert "TTY" in captured.err
    assert "\x1b" not in captured.err
    assert called == []


def test_parse_args_preserves_tui_and_serve_passthrough():
    parsed = L.parse_args(["--tui", "--once", "--width", "120",
                           "--height", "40", "--view", "providers"])
    assert parsed["mode"] == "tui" and parsed["once"] is True
    assert parsed["passthrough"] == ["--once", "--width", "120",
                                     "--height", "40", "--view", "providers"]
    parsed = L.parse_args(["--once", "--width", "120", "--height", "40"])
    assert parsed["once"] is True
    assert parsed["passthrough"] == ["--once", "--width", "120", "--height", "40"]
    parsed = L.parse_args(["--tui", "--no-start", "--service",
                           "http://127.0.0.1:9000"])
    assert parsed["no_start"] is True
    assert parsed["service"] == "http://127.0.0.1:9000"
    assert parsed["passthrough"] == []
    parsed = L.parse_args(["--serve", "--port", "9001", "--reload"])
    assert parsed["mode"] == "serve"
    assert parsed["passthrough"] == ["--port", "9001", "--reload"]
    parsed = L.parse_args(["--gui", "--port", "9002"])
    assert parsed["mode"] == "gui"
    assert parsed["passthrough"] == ["--port", "9002"]


@pytest.mark.parametrize("argv", [
    ["--web", "extra"], ["--doctor", "extra"], ["--bogus"], ["--service"],
    ["--width"], ["--web", "--once"],
])
def test_parse_args_rejects_bad_combinations(argv, capsys):
    try:
        parsed = L.parse_args(argv)
    except L.LauncherError as exc:
        assert exc.exit_code == 2
        assert str(exc).startswith("invalid_option")
    else:  # pragma: no cover - defensive
        raise AssertionError("accepted %r -> %r" % (argv, parsed))


# ---------------------------------------------------------- endpoint + auth


def test_service_url_normalization_and_loopback_only():
    info = L.normalize_service_url("http://127.0.0.1:8765")
    assert info["origin"] == "http://127.0.0.1:8765"
    assert info["api_base"] == "http://127.0.0.1:8765/api/v3"
    assert info["port"] == 8765
    assert L.normalize_service_url("http://127.0.0.1:8765/api/v3")["api_base"] == \
        "http://127.0.0.1:8765/api/v3"
    assert L.normalize_service_url("localhost:9000")["origin"] == \
        "http://localhost:9000"
    assert L.normalize_service_url("http://[::1]:9001")["origin"] == \
        "http://[::1]:9001"
    for bad in ("http://example.com:8765", "https://192.168.1.4:8765",
                "ftp://127.0.0.1:8765"):
        with pytest.raises(L.LauncherError) as caught:
            L.normalize_service_url(bad)
        assert caught.value.exit_code == 2


def test_default_endpoint_uses_env_file_and_refuses_non_loopback(isolated_env,
                                                                 monkeypatch):
    monkeypatch.setenv("ADVERGE_PORT", "8811")
    assert L.default_endpoint()["port"] == 8811
    monkeypatch.delenv("ADVERGE_PORT")
    env_file = isolated_env / "coding.env"
    env_file.write_text("ADVERGE_PORT=8812\n# comment\n", encoding="utf-8")
    monkeypatch.setenv("PEERFORGE_CODING_ENV_FILE", str(env_file))
    assert L.default_endpoint()["port"] == 8812
    monkeypatch.setenv("ADVERGE_HOST", "10.0.0.5")
    with pytest.raises(L.LauncherError) as caught:
        L.default_endpoint()
    assert "non_loopback_service" in str(caught.value)


def test_user_state_cache_and_runtime_paths_are_outside_checkout(isolated_env):
    state = L.user_state_dir()
    cache = L.user_cache_dir()
    assert str(state).startswith(str(isolated_env))
    assert str(cache).startswith(str(isolated_env))
    assert str(CHECKOUT) not in str(state)
    paths = L.runtime_paths(8765)
    assert paths["lock"] == state / "run" / "service-8765.lock"
    assert paths["pid"] == state / "run" / "service-8765.pid"
    assert paths["log"] == cache / "logs" / "service-8765.log"


def test_doctor_reports_health_state_config_auth_build_and_never_key(
        monkeypatch, capsys):
    secret = "sk-" + "doctor-super-secret"
    monkeypatch.setenv("ADVERGE_API_KEY", secret)
    monkeypatch.setattr(L, "health_status", lambda base, timeout=1.0: _healthy(base))
    rc = L.main(["--doctor"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "service: healthy" in out
    assert "loopback: only 127.0.0.1" in out
    assert "version:" in out and "build:" in out
    assert "state:" in out and "config:" in out and "cache:" in out
    assert "auth source: env:ADVERGE_API_KEY" in out
    assert secret not in out
    assert "\x1b" not in out


def test_doctor_reports_unavailable_without_autostart_and_names_auth_source(
        monkeypatch, capsys):
    monkeypatch.setattr(L, "health_status", lambda base, timeout=1.0: _unhealthy(base))
    monkeypatch.setattr(L, "start_or_reuse_service",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("start")))
    monkeypatch.delenv("ADVERGE_API_KEY", raising=False)
    rc = L.main(["--doctor"])
    out = capsys.readouterr().out
    assert rc == 1
    assert "service: unavailable" in out
    assert "auth source: none" in out
    assert "api_key" in out
    assert "\x1b" not in out


# -------------------------------------------------------- TTY default + flags


def test_default_tty_reuses_healthy_service_and_runs_tui(monkeypatch, capsys):
    commands = []

    def fake_execute(argv, env=None, cwd=None, replace=False):
        commands.append((list(argv), dict(env or {})))
        return 0

    monkeypatch.setattr(L, "health_status", lambda base, timeout=1.0: _healthy(base))
    monkeypatch.setattr(L, "_execute", fake_execute)
    monkeypatch.setattr(sys, "stdin", type("T", (), {"isatty": lambda self: True})())
    monkeypatch.setattr(sys, "stdout", type("T", (), {"isatty": lambda self: True})())
    monkeypatch.setattr(L, "start_or_reuse_service",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("start")))
    assert L.main([]) == 0
    assert len(commands) == 1
    argv, env = commands[0]
    assert argv == [sys.executable, "-m", "adverge.cli", "tui"]
    assert env["ADVERGE_API_BASE"] == "http://127.0.0.1:8765/api/v3"
    assert env["ADVERGE_STATE_DIR"] == str(L.user_state_dir())


def test_tui_passthrough_preserves_args_and_help_skips_service(monkeypatch):
    commands = []
    monkeypatch.setattr(L, "_execute",
                        lambda argv, env=None, cwd=None, replace=False:
                        commands.append((list(argv), dict(env or {}))) or 0)
    monkeypatch.setattr(L, "health_status", lambda base, timeout=1.0: _healthy(base))
    assert L.main(["--tui", "--width", "90", "--height", "30", "--once",
                   "--view", "providers"]) == 0
    assert commands[-1][0][4:] == ["--width", "90", "--height", "30", "--once",
                                   "--view", "providers"]
    assert commands[-1][1]["ADVERGE_API_BASE"] == "http://127.0.0.1:8765/api/v3"

    commands.clear()
    monkeypatch.setattr(L, "health_status",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("health")))
    assert L.main(["--tui", "--help"]) == 0
    assert commands[-1][0][-2:] == ["tui", "--help"]


def test_gui_mode_uses_native_launcher_and_passthrough(monkeypatch):
    commands = []
    monkeypatch.setenv("PEERFORGE_GUI_LAUNCHER", "/tmp/fake-native-gui")
    monkeypatch.setattr(L, "_execute",
                        lambda argv, env=None, cwd=None, replace=False:
                        commands.append(list(argv)) or 0)
    assert L.main(["--gui", "--port", "9002"]) == 0
    assert commands == [["/tmp/fake-native-gui", "--port", "9002"]]
    monkeypatch.delenv("PEERFORGE_GUI_LAUNCHER")
    assert L.gui_argv([]) == [sys.executable,
                              str(ROOT / "gui" / "native" / "peerforge_native.py")]


def test_serve_mode_preserves_existing_serve_arguments(monkeypatch):
    commands = []
    monkeypatch.setattr(L, "_execute",
                        lambda argv, env=None, cwd=None, replace=False:
                        commands.append(list(argv)) or 0)
    assert L.main(["--serve", "--port", "9100", "--reload"]) == 0
    assert commands == [[sys.executable, "-m", "adverge.cli", "serve",
                         "--port", "9100", "--reload"]]
    commands.clear()
    assert L.main(["--serve", "--help"]) == 0
    assert commands == [[sys.executable, "-m", "adverge.cli", "serve", "--help"]]


# -------------------------------------------------- attach / no-start / web


def test_service_url_is_attach_only_and_no_autostart(monkeypatch, capsys):
    commands = []
    monkeypatch.setattr(L, "health_status", lambda base, timeout=1.0: _healthy(base))
    monkeypatch.setattr(L, "start_or_reuse_service",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("start")))
    monkeypatch.setattr(L, "_execute",
                        lambda argv, env=None, cwd=None, replace=False:
                        commands.append((list(argv), dict(env or {}))) or 0)
    assert L.main(["--service", "http://127.0.0.1:9200", "--tui"]) == 0
    assert commands[-1][1]["ADVERGE_API_BASE"] == "http://127.0.0.1:9200/api/v3"

    monkeypatch.setattr(L, "health_status", lambda base, timeout=1.0: _unhealthy(base))
    assert L.main(["--service", "http://127.0.0.1:9200", "--tui"]) == 1
    assert "service_unavailable" in capsys.readouterr().err


def test_no_start_names_unavailable_without_autostart(monkeypatch, capsys):
    monkeypatch.setattr(L, "health_status", lambda base, timeout=1.0: _unhealthy(base))
    monkeypatch.setattr(L, "start_or_reuse_service",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("start")))
    assert L.main(["--no-start", "--tui"]) == 1
    err = capsys.readouterr().err
    assert "service_unavailable" in err and "--no-start" in err
    assert "\x1b" not in err


def test_once_never_autostarts_and_passes_args(monkeypatch):
    commands = []
    monkeypatch.setattr(L, "health_status", lambda base, timeout=1.0: _unhealthy(base))
    monkeypatch.setattr(L, "start_or_reuse_service",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("start")))
    monkeypatch.setattr(L, "_execute",
                        lambda argv, env=None, cwd=None, replace=False:
                        commands.append((list(argv), dict(env or {}))) or 0)
    assert L.main(["--once", "--width", "120", "--height", "40"]) == 0
    assert commands[-1][0] == [sys.executable, "-m", "adverge.cli", "tui",
                               "--once", "--width", "120", "--height", "40"]
    assert commands[-1][1]["ADVERGE_API_BASE"] == "http://127.0.0.1:8765/api/v3"


def test_once_with_service_url_uses_explicit_base_without_start(monkeypatch):
    commands = []
    monkeypatch.setattr(L, "health_status", lambda base, timeout=1.0: _unhealthy(base))
    monkeypatch.setattr(L, "start_or_reuse_service",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("start")))
    monkeypatch.setattr(L, "_execute",
                        lambda argv, env=None, cwd=None, replace=False:
                        commands.append((list(argv), dict(env or {}))) or 0)
    assert L.main(["--service", "http://127.0.0.1:9300", "--once"]) == 0
    assert commands[-1][1]["ADVERGE_API_BASE"] == "http://127.0.0.1:9300/api/v3"


def test_once_no_start_names_unavailable(monkeypatch, capsys):
    monkeypatch.setattr(L, "health_status", lambda base, timeout=1.0: _unhealthy(base))
    assert L.main(["--once", "--no-start"]) == 1
    assert "service_unavailable" in capsys.readouterr().err


def test_web_uses_xdg_open_and_names_missing_or_failed_opener(monkeypatch, capsys):
    monkeypatch.setattr(L, "health_status", lambda base, timeout=1.0: _healthy(base))
    opened = []

    class Result:
        returncode = 0

    monkeypatch.setattr(L.shutil, "which", lambda name, path=None: "/usr/bin/xdg-open")
    monkeypatch.setattr(L.subprocess, "run",
                        lambda argv, *a, **k: opened.append(list(argv)) or Result())
    assert L.main(["--web"]) == 0
    assert opened == [["/usr/bin/xdg-open", "http://127.0.0.1:8765/"]]

    monkeypatch.setattr(L.shutil, "which", lambda name, path=None: None)
    assert L.main(["--web"]) == 1
    err = capsys.readouterr().err
    assert "web_open_unavailable" in err

    monkeypatch.setattr(L.shutil, "which", lambda name, path=None: "/usr/bin/xdg-open")

    class BadResult:
        returncode = 4

    monkeypatch.setattr(L.subprocess, "run", lambda argv, *a, **k: BadResult())
    assert L.main(["--web"]) == 1
    assert "web_open_failed" in capsys.readouterr().err


def test_web_autostart_uses_service_origin(monkeypatch):
    started = []
    opened = []

    class Result:
        returncode = 0
        stderr = ""

    monkeypatch.setattr(L, "health_status", lambda base, timeout=1.0: _unhealthy(base))
    monkeypatch.setattr(L, "start_or_reuse_service",
                        lambda env=None, preferred_port=None:
                        started.append(preferred_port) or {
                            "origin": "http://127.0.0.1:8766",
                            "api_base": "http://127.0.0.1:8766/api/v3",
                            "port": 8766, "started": True, "reused": False})
    monkeypatch.setattr(L.shutil, "which", lambda name, path=None: "/usr/bin/xdg-open")
    monkeypatch.setattr(L.subprocess, "run",
                        lambda argv, *a, **k: opened.append(list(argv)) or Result())
    assert L.main(["--web"]) == 0
    assert started == [8765]
    assert opened == [["/usr/bin/xdg-open", "http://127.0.0.1:8766/"]]


# --------------------------------------------------------------- autostart


class _FakeProc:
    def __init__(self, pid=4321, rc=None, args=None, kwargs=None):
        self.pid = pid
        self.returncode = rc
        self.args = args
        self.kwargs = kwargs
        self.poll_value = rc

    def poll(self):
        return self.poll_value

    def terminate(self):
        self.returncode = -15

    def kill(self):
        self.returncode = -9

    def wait(self, timeout=None):
        self.returncode = self.returncode if self.returncode is not None else 0
        return self.returncode


def test_autostart_uses_existing_serve_entry_loopback_and_user_state(
        isolated_env, monkeypatch):
    health_calls = {"n": 0}

    def health(base, timeout=1.0):
        health_calls["n"] += 1
        return _unhealthy(base)

    monkeypatch.setattr(L, "health_status", health)
    monkeypatch.setattr(L, "choose_start_port", lambda host, preferred: preferred)
    launched = {}
    fake = _FakeProc()

    def fake_popen(argv, **kwargs):
        launched["argv"] = list(argv)
        launched["kwargs"] = kwargs
        return fake

    monkeypatch.setattr(L.subprocess, "Popen", fake_popen)
    waited = {}
    monkeypatch.setattr(L, "wait_ready",
                        lambda api_base, timeout=None, proc=None, log_path=None:
                        waited.update({"base": api_base, "timeout": timeout,
                                       "proc": proc, "log": log_path})
                        or _healthy(api_base))
    monkeypatch.setattr(L, "_stop_process",
                        lambda proc: launched.setdefault("stopped", True))
    result = L.start_or_reuse_service()
    assert result["started"] is True and result["reused"] is False
    assert result["pid"] == 4321
    argv = launched["argv"]
    assert argv[:4] == [sys.executable, "-m", "adverge.cli", "serve"]
    assert "--host" in argv and argv[argv.index("--host") + 1] == "127.0.0.1"
    assert argv[argv.index("--port") + 1] == "8765"
    assert "--allow-remote-bind" not in argv
    env = launched["kwargs"]["env"]
    assert env["ADVERGE_HOST"] == "127.0.0.1"
    assert env["ADVERGE_PORT"] == "8765"
    assert env["ADVERGE_STATE_DIR"] == str(L.user_state_dir())
    assert str(ROOT) in env["PYTHONPATH"]
    assert "ADVERGE_API_KEY" not in env
    assert launched["kwargs"]["stdin"] is L.subprocess.DEVNULL
    assert launched["kwargs"]["start_new_session"] is True
    assert "stopped" not in launched
    paths = L.runtime_paths(8765)
    assert paths["pid"].read_text(encoding="utf-8").strip() == "4321"
    assert stat.S_IMODE(paths["pid"].stat().st_mode) == 0o600
    assert paths["lock"].is_file()
    assert paths["log"].is_file()
    assert stat.S_IMODE(paths["log"].stat().st_mode) == 0o600
    assert waited["proc"] is fake and waited["base"] == "http://127.0.0.1:8765/api/v3"


def test_autostart_rechecks_under_lock_and_reuses(monkeypatch):
    responses = [_unhealthy(), _healthy()]
    monkeypatch.setattr(L, "health_status",
                        lambda base, timeout=1.0: responses.pop(0) if responses else _healthy(base))
    monkeypatch.setattr(L, "choose_start_port", lambda host, preferred: preferred)
    monkeypatch.setattr(L.subprocess, "Popen",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("spawn")))
    result = L.start_or_reuse_service()
    assert result["reused"] is True and result["started"] is False


def test_autostart_reuses_live_pid_without_spawning(monkeypatch):
    monkeypatch.setattr(L, "health_status", lambda base, timeout=1.0: _unhealthy(base))
    monkeypatch.setattr(L, "choose_start_port", lambda host, preferred: preferred)
    paths = L.runtime_paths(8765)
    L._secure_dir(paths["pid"].parent)
    L._write_pid(paths["pid"], os.getpid())
    monkeypatch.setattr(L, "_pid_alive", lambda pid: True)
    monkeypatch.setattr(L, "wait_ready",
                        lambda api_base, timeout=None, proc=None, log_path=None:
                        _healthy(api_base))
    monkeypatch.setattr(L.subprocess, "Popen",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("spawn")))
    result = L.start_or_reuse_service()
    assert result["reused"] is True and result["pid"] == os.getpid()


def test_autostart_stops_failed_process_and_removes_pid(monkeypatch):
    monkeypatch.setattr(L, "health_status", lambda base, timeout=1.0: _unhealthy(base))
    monkeypatch.setattr(L, "choose_start_port", lambda host, preferred: preferred)
    fake = _FakeProc()
    monkeypatch.setattr(L.subprocess, "Popen", lambda *a, **k: fake)
    stopped = []
    monkeypatch.setattr(L, "_stop_process", lambda proc: stopped.append(proc))
    monkeypatch.setattr(L, "wait_ready",
                        lambda *a, **k: (_ for _ in ()).throw(
                            L.LauncherError("service_start_timeout: no readiness", 1)))
    with pytest.raises(L.LauncherError) as caught:
        L.start_or_reuse_service()
    assert "service_start_timeout" in str(caught.value)
    assert stopped == [fake]
    assert not L.runtime_paths(8765)["pid"].exists()


def test_trust_plane_refusal_blocks_service_start(monkeypatch):
    monkeypatch.setenv("PEERFORGE_TRUST_PLANE_READ_ONLY", "1")
    monkeypatch.setattr(L, "health_status", lambda base, timeout=1.0: _unhealthy(base))
    monkeypatch.setattr(L, "choose_start_port", lambda host, preferred: preferred)
    monkeypatch.setattr(L, "_verify_trust_plane",
                        lambda env, python: (_ for _ in ()).throw(
                            L.LauncherError("trust_plane_refused: writable", 1)))
    monkeypatch.setattr(L.subprocess, "Popen",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("spawn")))
    with pytest.raises(L.LauncherError) as caught:
        L.start_or_reuse_service()
    assert "trust_plane_refused" in str(caught.value)


def test_choose_start_port_scans_when_preferred_is_busy(monkeypatch):
    monkeypatch.setattr(L, "port_free",
                        lambda host, port: port == 8766 or port > 8766)
    assert L.choose_start_port("127.0.0.1", 8765) == 8766


def test_service_python_prefers_env_override(monkeypatch):
    monkeypatch.setenv("PEERFORGE_BACKEND_PYTHON", "/tmp/custom-python")
    assert L.service_python() == "/tmp/custom-python"
    monkeypatch.delenv("PEERFORGE_BACKEND_PYTHON")
    assert L.service_python() == sys.executable


# ------------------------------------------------------- packaging/desktop


def test_desktop_entries_are_distinct_gui_and_tui_contracts():
    gui = _desktop_values(ROOT / "packaging" / "debian"
                          / "peerforge-adverge-coding.desktop")
    tui = _desktop_values(ROOT / "packaging" / "debian"
                          / "peerforge-adverge-coding-tui.desktop")
    assert gui["Name"] == "Coding (GUI)"
    assert gui["Exec"] == "coding --gui"
    assert gui["Terminal"] == "false"
    assert gui["Icon"] == "/usr/share/icons/hicolor/scalable/apps/peerforge-adverge-coding.svg"
    assert tui["Name"] == "Coding (TUI)"
    assert tui["Exec"] == "coding --tui"
    assert tui["Terminal"] == "true"
    assert tui["Icon"] == "utilities-terminal"
    assert tui["TryExec"] == "coding"
    assert gui["Name"] != tui["Name"]
    guide = (ROOT / "scripts" / "build_deb.sh").read_text(encoding="utf-8")
    assert "Name=PeerForge Adverge Coding User Guide" in guide
    assert "peerforge-adverge-coding-guide.desktop" in guide


def test_packaging_installs_both_canonical_launchers_and_legacy_wrapper():
    script = (ROOT / "scripts" / "build_deb.sh").read_text(encoding="utf-8")
    for token in (
        'cat > "$STAGE/usr/bin/coding"',
        'cat > "$STAGE/usr/bin/pf-coding"',
        'exec /usr/bin/python3 -m adverge.launcher "$@"',
        'chmod 755 "$STAGE/usr/bin/coding" "$STAGE/usr/bin/pf-coding"',
        'if [ "${1:-}" = "--tui" ]',
        'exec /usr/bin/python3 -m adverge.cli tui "$@"',
        'exec /usr/bin/python3 -m adverge.cli serve "$@"',
        'cat > "$STAGE/usr/bin/$NAME-gui"',
        '"$STAGE/usr/share/applications/$NAME-tui.desktop"',
        'update-desktop-database',
    ):
        assert token in script or token in (
            ROOT / "packaging" / "debian" / "postinst").read_text(encoding="utf-8"), token
    block_one = script.split("cat > \"$STAGE/usr/bin/coding\"", 1)[1].split(
        "cat > \"$STAGE/usr/bin/pf-coding\"", 1)[0]
    block_two = script.split("cat > \"$STAGE/usr/bin/pf-coding\"", 1)[1].split(
        'chmod 755', 1)[0]
    assert block_one == block_two
    verify = (ROOT / "scripts" / "verify_deb.sh").read_text(encoding="utf-8")
    assert "check usr/bin/coding" in verify and "check usr/bin/pf-coding" in verify
    assert "cmp -s \"$TMP/root/usr/bin/coding\" \"$TMP/root/usr/bin/pf-coding\"" in verify


def test_installed_wrapper_if_present_forwards_version_without_tty(capsys):
    wrapper = Path("/usr/bin/coding")
    if not wrapper.is_file():
        pytest.skip("/usr/bin/coding is not installed on this host")
    proc = __import__("subprocess").run(
        [str(wrapper), "--version"], capture_output=True, text=True, timeout=20)
    assert proc.returncode == 0
    assert L.version() in proc.stdout
    assert "\x1b" not in proc.stdout + proc.stderr


def test_no_secret_leak_in_launcher_help_version_doctor_or_argv(monkeypatch, capsys):
    secret = "sk-" + "launcher-secret-value"
    monkeypatch.setenv("ADVERGE_API_KEY", secret)
    monkeypatch.setattr(L, "health_status", lambda base, timeout=1.0: _healthy(base))
    commands = []
    monkeypatch.setattr(L, "_execute",
                        lambda argv, env=None, cwd=None, replace=False:
                        commands.append(list(argv)) or 0)
    for argv in (["--help"], ["--version"], ["--doctor"], ["--once"]):
        assert L.main(argv) in (0, 1)
        captured = capsys.readouterr()
        assert secret not in captured.out + captured.err
    for command in commands:
        assert secret not in " ".join(command)
