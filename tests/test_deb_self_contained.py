"""The coding .deb must ship the app; no build-host path may survive."""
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
from pathlib import Path

import pytest

REPO = _repo_root()


def _deb() -> Path:
    bases = [REPO / "releases" / "work"]
    bases += sorted((REPO / "releases").glob("v*"))
    bases.append(REPO / "dist")
    debs = [deb for base in bases if base.is_dir()
            for deb in base.glob("peerforge-adverge-coding_*.deb")]
    if not debs:
        pytest.skip("no built deb in releases/work, releases/v*/ or dist/")
    return max(debs, key=lambda path: path.stat().st_mtime)


@pytest.fixture()
def payload(tmp_path):
    if not shutil.which("dpkg-deb"):
        pytest.skip("dpkg-deb unavailable")
    root = tmp_path / "root"
    subprocess.run(["dpkg-deb", "-x", str(_deb()), str(root)], check=True)
    return root


def test_payload_ships_the_application(payload):
    app = payload / "opt/peerforge-adverge-coding"
    assert (app / "adverge/cli.py").is_file()
    assert (app / "gui/backend/main.py").is_file()
    assert len(list(app.rglob("*.py"))) > 800
    # Clean-up: state directories exist empty; design/development material does
    # not ship, and the user guide is the packaged documentation.
    assert (app / "tasks").is_dir() and list((app / "tasks").iterdir()) == []
    assert (app / "ledger").is_dir() and list((app / "ledger").iterdir()) == []
    assert not (app / "design").exists(), "design material travelled into the payload"
    assert not (app / "reports").exists()
    assert (app / "docs/UPLOAD_GUIDE.md").is_file()
    wrapper = (payload / "usr/bin/peerforge-adverge-coding").read_text()
    assert "/opt/peerforge-adverge-coding" in wrapper
    assert 'if [ "${1:-}" = "--tui" ]' in wrapper
    assert 'adverge.cli tui "$@"' in wrapper
    assert 'adverge.cli serve "$@"' in wrapper


def test_unit_uses_the_installed_prefix(payload):
    unit = (payload / "lib/systemd/system/peerforge-adverge-coding.service").read_text()
    assert "WorkingDirectory=/opt/peerforge-adverge-coding" in unit
    assert "/media/" not in unit and "/home/" not in unit


def test_no_build_host_paths_survive(payload):
    offenders = []
    for path in payload.rglob("*"):
        if not path.is_file() or path.stat().st_size > 8_000_000:
            continue
        try:
            raw = path.read_bytes()
        except OSError:
            continue
        if b"\x00" in raw:
            continue  # compiled binaries carry debug paths; they are not runtime deps
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if str(Path.home()) in text or ("/media/" + Path.home().name + "/") in text:
            offenders.append(str(path.relative_to(payload)))
    assert offenders == [], f"build-host paths in payload: {offenders[:5]}"
