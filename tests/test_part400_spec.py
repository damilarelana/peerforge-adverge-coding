"""PART 400 gate: the packaged guide is reachable and has all editions."""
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


def _text() -> str:
    return LIVE.read_text(encoding="utf-8")


def _part() -> str:
    text = _text()
    start = text.index("# PART 400 —")
    after = text.find("# PART ", start + 1)
    return text[start:] if after == -1 else text[start:after]


def test_part_400_is_recorded_and_the_archive_matches():
    text = _text()
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 400
    header = "\n".join(text.splitlines()[:6])
    scope = re.search(r"Parts 0–(\d+)", header)
    assert scope and int(scope.group(1)) >= 400
    assert LIVE.read_bytes() == ARCHIVE.read_bytes()
    marker = text.index("# END-SPEC ADDENDUM — PART 400")
    heading = text.index("# PART 400 —")
    assert marker < heading
    assert text[:heading].count("# END-SPEC ADDENDUM — PART 400") == 1


def test_allocation_and_next_free():
    part = _part()
    assert "PART 400; INV-5687 (1); CHK-1049 (1)" in part
    assert "**Next free after PART 400:** PART 401; INV-5688; CHK-1050." in part
    assert re.findall(r"^\|\s*(INV-\d+)\s*\|", part, re.M) == ["INV-5687"]
    assert re.findall(r"^\|\s*(CHK-\d+)\s*\|", part, re.M) == ["CHK-1049"]


def test_no_placeholder_tokens():
    for token in ("TODO", "FIXME", "TBD", "STUB"):
        assert token not in _part(), token


def test_the_guide_route_and_editions_are_the_ones_the_part_names():
    server = (ROOT / "gui" / "backend" / "main.py").read_text()
    nav = (ROOT / "gui" / "frontend" / "shell" / "pf-shell.js").read_text()
    assert '"/docs/user-guide"' in server
    assert 'href: "/docs/user-guide/"' in nav
    for name in ("USER-GUIDE.md", "user-guide.pdf", "REFERENCE.md", "reference.html"):
        assert (ROOT / "docs" / "user-guide" / name).is_file(), name
