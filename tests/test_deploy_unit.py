"""Row 7: the shipped unit gates the control plane and confines writes."""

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


from pathlib import Path

UNIT = _repo_root() / "deploy" / "peerforge.service"


def test_the_unit_runs_the_read_only_preflight_and_confines_writes():
    text = UNIT.read_text(encoding="utf-8")
    assert "verify_trust_plane.py --require-read-only" in text
    assert "PEERFORGE_TRUST_PLANE_READ_ONLY=1" in text
    assert "Environment=ADVERGE_USE_STATE_ROOT=1" in text
    assert "ProtectSystem=strict" in text
    assert "ReadWritePaths=/var/lib/peerforge-adverge-coding" in text
    assert "ReadWritePaths=/opt/peerforge-adverge-coding/" not in text
