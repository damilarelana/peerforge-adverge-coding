"""Part 376 — every path the unit makes writable must exist before it starts.

Measured on a real install of 9.10.10: `peerforge-adverge-coding.service` sat in
`activating (auto-restart)` with the restart counter at 5155 and the journal
saying

    Failed to set up mount namespacing: /opt/peerforge-adverge-coding/ledger:
    No such file or directory        (status=226/NAMESPACE)

systemd builds the service's mount namespace before `ExecStart` runs, so a
`ReadWritePaths=` entry that does not exist is a hard start failure — and the
engine cannot create it, because creating it is what it was never allowed to do.
The package has to lay the directories down.

This test reads the shipped unit and the postinst, so a new writable path cannot
be added without the line that creates it.
"""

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


import re
from pathlib import Path

ROOT = _repo_root()
UNIT = ROOT / "deploy" / "peerforge.service"
POSTINST = ROOT / "packaging" / "debian" / "postinst"
PREFIX = "/opt/peerforge-adverge-coding/"


def writable_paths():
    """The unit's ReadWritePaths under the app prefix, as relative paths."""
    text = UNIT.read_text(encoding="utf-8")
    found = []
    for line in text.splitlines():
        if not line.startswith("ReadWritePaths="):
            continue
        value = line.split("=", 1)[1].strip()
        if value.startswith(PREFIX):
            found.append(value[len(PREFIX):])
    return found


def test_the_unit_declares_writable_paths():
    assert writable_paths(), "a unit with no ReadWritePaths cannot write its own state"


def test_the_postinst_creates_every_writable_path():
    script = POSTINST.read_text(encoding="utf-8")
    loop = re.search(r"for path in ([^;]+); do", script)
    assert loop, "the postinst creates the writable paths in a loop"
    declared = {item.strip() for item in loop.group(1).split()}
    missing = [path for path in writable_paths() if path not in declared]
    assert not missing, "unit makes these writable but nothing creates them: %s" % missing


def test_the_directories_are_created_before_the_service_starts():
    script = POSTINST.read_text(encoding="utf-8")
    assert script.index('mkdir -p "$APP/$path"') < script.index("systemctl restart")
    assert 'chown -R peerforge:peerforge "$APP/tasks"' in script, (
        "the engine runs as peerforge and has to own what it writes")


def test_the_staged_tree_is_readable_by_the_service_user():
    """Measured on 9.10.10: `adverge/routing/health.py` shipped 0600 root:root
    (`cp -a` preserved a source mode), and the unit died with PermissionError
    under `User=peerforge`. The build normalises modes; a package must not
    inherit the maintainer's umask."""
    script = (ROOT / "scripts" / "build_deb.sh").read_text(encoding="utf-8")
    assert 'chmod -R a+rX "$APP"' in script


def test_the_installed_service_can_read_its_own_code():
    """A guard against the mode, not the line: any tracked source file that is
    unreadable by group or other becomes unreadable once the package is
    installed under a service user."""
    bad = [
        str(path.relative_to(ROOT))
        for path in (ROOT / "adverge").rglob("*.py")
        if path.is_file() and not ((path.stat().st_mode & 0o044) == 0o044)
    ]
    assert not bad, "these files ship unreadable by the service user: %s" % bad[:5]


def test_the_package_writes_the_version_it_was_built_as():
    """A service must not misreport its own build. Measured: 9.10.12 answered
    `build: 9.10.0` because the value was a constant in the route."""
    script = (ROOT / "scripts" / "build_deb.sh").read_text(encoding="utf-8")
    assert "> \"$APP/VERSION\"" in script
    main = (ROOT / "gui" / "backend" / "main.py").read_text(encoding="utf-8")
    assert 'def _build_id() -> str:' in main
    assert 'CHECKOUT_ROOT' in main and 'base / "VERSION"' in main
    assert '"build": _build_id()' in main


def test_the_port_probe_runs_after_our_own_service_is_stopped():
    """Measured upgrading 9.10.12 -> 9.10.13: the only listener on 8765 was the
    service being replaced, so the probe concluded the port was a stranger's and
    moved this engine to 8766 — permanently, for every upgrade."""
    script = POSTINST.read_text(encoding="utf-8")
    stop = script.index('systemctl stop "$NAME.service"')
    probe = script.index("ss -ltn 2>/dev/null | grep -q ':8765 '")
    assert stop < probe, "the probe must not see our own predecessor"


def test_an_automatic_port_move_is_reverted_when_the_port_is_free():
    script = POSTINST.read_text(encoding="utf-8")
    assert "grep -qF '# Port 8765 was bound at install time'" in script
    assert "ADVERGE_PORT=8766$/ADVERGE_PORT=8765/" in script, (
        "only the port line changes; an operator's key in the same file survives")
    assert "grep -v '^# Port 8765 was bound at install time'" in script
