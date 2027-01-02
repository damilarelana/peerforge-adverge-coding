"""Native desktop client contract (Part 360).

These tests are deliberately split between unit checks that need no display
and one package check that builds the real ``.deb``. The GUI itself is
verified by the launcher's ``--selftest`` mode, which loads the shell once and
exits; a headless CI box cannot assert pixels, but it can assert that the
binary, desktop entry, icon, and sidecar wiring are present.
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



import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = _repo_root()
NAME = "peerforge-adverge-coding"
DESKTOP = ROOT / "packaging" / "debian" / (NAME + ".desktop")
ICON = ROOT / "packaging" / "debian" / (NAME + ".svg")

sys.path.insert(0, str(ROOT))
from gui.native import peerforge_native as native  # noqa: E402


def test_module_imports_without_gtk():
    """The launcher must be importable where gi is absent (CI, service)."""
    assert not hasattr(native, "Gtk")
    assert native.PRODUCT_NAME == "PeerForge Adverge"
    assert native.APP_TITLE == "PeerForge Adverge Coding"


def test_headless_launch_is_refused_before_a_sidecar(monkeypatch, capsys):
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.setattr(native, "_load_gtk",
                        lambda: (_ for _ in ()).throw(
                            native.NativeDependencyError("no display")))
    assert native.main(["--port", "8803"]) == 2
    assert "graphical display" in capsys.readouterr().err


def test_headless_failure_does_not_try_to_open_a_dialog(monkeypatch, capsys):
    """A refusal on a server must stay a message, not a second GTK failure."""
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    called = []
    monkeypatch.setattr(native, "_load_gtk", lambda: called.append("gtk"))
    assert native._fatal("No graphical display was found.") == 2
    assert called == []
    assert "No graphical display" in capsys.readouterr().err


def test_dry_run_resolves_without_a_display(monkeypatch, capsys):
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.setattr(native, "choose_endpoint", lambda host, port: (8765, False))
    monkeypatch.setattr(native, "resolve_backend_python", lambda: "/usr/bin/python3")
    assert native.main(["--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "url=http://127.0.0.1:8765/" in out
    assert "attach=no" in out
    assert "backend_python=/usr/bin/python3" in out


def test_dry_run_rejects_a_non_loopback_url(capsys):
    assert native.main(["--dry-run", "--url", "https://example.com/"]) == 2
    assert "loopback" in capsys.readouterr().err


def test_loopback_url_rules():
    assert native.is_loopback_url("http://127.0.0.1:8765/")
    assert native.is_loopback_url("http://localhost:8765/#/work/swarm_convergence")
    assert not native.is_loopback_url("https://example.com/")
    assert not native.is_loopback_url("file:///etc/passwd")


def test_navigation_is_origin_pinned():
    origin = "http://127.0.0.1:8765"
    assert native.is_allowed_navigation(origin + "/#/overview/home", origin)
    assert native.is_allowed_navigation("about:blank", origin)
    assert native.is_allowed_navigation("http://127.0.0.1/", "http://127.0.0.1:80")
    assert not native.is_allowed_navigation("http://127.0.0.1:8766/", origin)
    assert not native.is_allowed_navigation("https://example.com/", origin)
    assert not native.is_allowed_navigation("file:///etc/passwd", origin)


def test_external_links_leave_the_window_but_internal_routes_do_not():
    origin = "http://127.0.0.1:8765"
    assert native.should_open_external("https://example.com/docs", origin)
    assert native.should_open_external("http://127.0.0.1:9999/", origin)
    assert not native.should_open_external(origin + "/#/work/swarm_convergence", origin)
    assert not native.should_open_external("file:///etc/passwd", origin)
    assert not native.should_open_external("about:blank", origin)


def test_download_destination_stays_in_the_download_folder(tmp_path):
    first = native.download_destination("../../run-1.json", tmp_path)
    assert first.parent == tmp_path
    assert first.name == "run-1.json"
    assert first.as_posix().startswith(tmp_path.as_posix() + "/")
    first.write_text("x", encoding="utf-8")
    second = native.download_destination("../../run-1.json", tmp_path)
    assert second.name == "run-1-1.json"
    assert second.parent == tmp_path


def test_download_destination_never_uses_an_empty_or_hostile_name(tmp_path):
    assert native.download_destination("", tmp_path).name == "peerforge-download"
    hostile = native.download_destination("a/b\\c:d?.json", tmp_path)
    assert hostile.parent == tmp_path
    assert "/" not in hostile.name and "\\" not in hostile.name
    assert hostile.name.endswith(".json")


def test_download_destination_does_not_write_through_a_symlink(tmp_path):
    outside = tmp_path.parent / (tmp_path.name + "-outside.json")
    outside.write_text("keep", encoding="utf-8")
    link = tmp_path / "run.json"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("symlinks are not available on this filesystem")
    chosen = native.download_destination("run.json", tmp_path)
    assert chosen.name == "run-1.json"
    assert chosen.parent == tmp_path


def test_free_port_is_actually_free():
    port = native.free_port()
    assert 0 < port < 65536
    assert native.port_is_free(native.DEFAULT_HOST, port)


def test_backend_environment_keeps_key_off_the_command_line():
    key = "test-key-not-in-argv"
    env = native.backend_environment(native.DEFAULT_HOST, 8765, key)
    command = native.backend_command("/usr/bin/python3", native.DEFAULT_HOST, 8765)
    assert env["ADVERGE_API_KEY"] == key
    assert env["ADVERGE_HOST"] == native.DEFAULT_HOST
    assert "uvicorn" in command
    assert key not in " ".join(command)


def test_explicit_backend_interpreter_is_honoured(monkeypatch):
    if not native._python_has_backend(sys.executable):
        pytest.skip("this interpreter has no fastapi/uvicorn")
    monkeypatch.setenv("PEERFORGE_BACKEND_PYTHON", sys.executable)
    assert native.resolve_backend_python() == sys.executable


def test_choose_endpoint_attaches_to_an_engine(monkeypatch):
    monkeypatch.setattr(native, "port_is_free", lambda host, port: False)
    monkeypatch.setattr(native, "peerforge_at", lambda host, port, timeout=0.8: True)
    assert native.choose_endpoint("127.0.0.1", 8765) == (8765, True)


def test_choose_endpoint_avoids_an_unrelated_listener(monkeypatch):
    monkeypatch.setattr(native, "port_is_free", lambda host, port: False)
    monkeypatch.setattr(native, "peerforge_at", lambda host, port, timeout=0.8: False)
    monkeypatch.setattr(native, "free_port", lambda host="127.0.0.1": 9999)
    assert native.choose_endpoint("127.0.0.1", 8765) == (9999, False)


def test_desktop_entry_points_at_the_packaged_binary():
    values = {}
    for line in DESKTOP.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    assert values["Type"] == "Application"
    assert values["Name"] == "Coding (GUI)"
    assert values["Exec"] == "coding --gui"
    assert values["Icon"] == "/usr/share/icons/hicolor/scalable/apps/%s.svg" % NAME
    assert values["Terminal"] == "false"
    assert values["StartupWMClass"] == "PeerForge Adverge Coding"
    assert ICON.is_file()
    assert "<svg" in ICON.read_text(encoding="utf-8")


def test_control_declares_the_native_dependencies():
    text = (ROOT / "packaging" / "debian" / "control").read_text(encoding="utf-8")
    assert "python3-gi" in text
    assert "gir1.2-gtk-3.0" in text
    assert "gir1.2-webkit2-4.1" in text


def test_install_script_exposes_a_gui_mode():
    text = (ROOT / "scripts" / "install.sh").read_text(encoding="utf-8")
    assert "gui|all)" in text
    assert "$NAME-gui" in text


@pytest.mark.skipif(shutil.which("dpkg-deb") is None,
                    reason="dpkg-deb is not installed")
def test_package_contains_the_native_client(tmp_path):
    result = subprocess.run(
        ["bash", str(ROOT / "scripts" / "build_deb.sh"), "--out", str(tmp_path)],
        cwd=str(ROOT), capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    debs = sorted(tmp_path.glob("*.deb"))
    assert debs, "build produced no .deb"
    listing = subprocess.run(["dpkg-deb", "-c", str(debs[0])],
                             capture_output=True, text=True, check=True).stdout
    assert "./usr/bin/%s-gui" % NAME in listing
    assert "./usr/share/applications/%s.desktop" % NAME in listing
    assert "./usr/share/icons/hicolor/scalable/apps/%s.svg" % NAME in listing
    assert "./opt/%s/gui/native/peerforge_native.py" % NAME in listing
    assert "./opt/%s/config/shared_manifest.json" % NAME in listing
    # A sequential-chain worktree is runtime state, not product content.
    assert not any("/seq/step-" in line and "/tree/" in line
                   for line in listing.splitlines()), (
        "the package contains a chain worktree")
    info = subprocess.run(["dpkg-deb", "-I", str(debs[0])],
                          capture_output=True, text=True, check=True).stdout
    assert "gir1.2-webkit2-4.1" in info
