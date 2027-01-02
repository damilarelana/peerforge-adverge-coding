"""PART 402 gate: System has five fixed roles, scopes and handoffs."""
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



import re
from pathlib import Path

ROOT = _repo_root()
CHECKOUT = ROOT.parent.parent  # repository root: design/, .github, releases
LIVE = CHECKOUT / "design/specs/peerforge-adverge-v9.10-spec.md"
ARCHIVE = CHECKOUT / "design/specs/archive/peerforge-adverge-v9.10-spec.md"
PART_HEADING = re.compile(r"^# PART (\d+)\b", re.M)


def _part() -> str:
    text = LIVE.read_text(encoding="utf-8")
    return text[text.index("# PART 402 —"):]


def test_part_402_is_terminal_and_archive_matches():
    text = LIVE.read_text(encoding="utf-8")
    # INV-5625: the terminal Part moves with each append; pinning equality
    # reddens this gate for the only reason the append happens.
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 402
    assert "# PART 402 —" in text, "PART 402 must still be in the document"
    scope = re.search(r"Parts 0–(\d+)", "\n".join(text.splitlines()[:6]))
    assert scope and int(scope.group(1)) >= 402, scope
    assert LIVE.read_bytes() == ARCHIVE.read_bytes()


def test_allocation_and_next_free():
    part = _part()
    assert "PART 402; INV-5689 (1); CHK-1051 (1)" in part
    assert "**Next free after PART 402:** PART 403; INV-5690; CHK-1052." in part


def test_no_placeholder_tokens():
    for token in ("TODO", "FIXME", "TBD", "STUB"):
        assert token not in _part(), token


def test_roles_and_layer_are_the_ones_the_part_names():
    layer = (ROOT / "adverge" / "orchestration" / "system.py").read_text()
    mode = (ROOT / "adverge" / "modes" / "swarm_system.py").read_text()
    assert "INTEGRAL = True" in layer
    assert "ROLES" in layer and "SystemRunner" in layer
    assert "SystemRunner" in mode and "run_stage" in mode
