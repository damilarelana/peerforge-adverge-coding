"""PART 396 gate: the invocation lifecycle at coding's spawn seams."""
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
    start = text.index("# PART 396 —")
    after = text.find("# PART ", start + 1)
    return text[start:] if after == -1 else text[start:after]


def test_part_396_is_present_and_the_banner_reaches_it():
    text = _text()
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 396
    header = "\n".join(text.splitlines()[:6])
    scope = re.search(r"Parts 0–(\d+)", header)
    assert scope and int(scope.group(1)) >= 396
    marker = text.index("# END-SPEC ADDENDUM — PART 396")
    heading = text.index("# PART 396 —")
    assert marker < heading
    assert text[:heading].count("# END-SPEC ADDENDUM — PART 396") == 1


def test_allocation_and_ids():
    part = _part()
    assert "PART 396; INV-5683 (1); CHK-1045 (1)" in part
    assert "**Next free after PART 396:** PART 397; INV-5684; CHK-1046." in part
    assert re.findall(r"^\|\s*(INV-\d+)\s*\|", part, re.M) == ["INV-5683"]
    assert re.findall(r"^\|\s*(CHK-\d+)\s*\|", part, re.M) == ["CHK-1045"]


def test_no_placeholder_tokens():
    for token in ("TODO", "FIXME", "TBD", "STUB"):
        assert token not in _part(), token


def test_archive_is_byte_identical():
    assert LIVE.read_bytes() == ARCHIVE.read_bytes()


def test_the_seams_use_the_scope():
    source = (ROOT / "adverge" / "phases" / "agent_spawner.py").read_text(
        encoding="utf-8")
    assert "InvocationScope.begin" in source
    assert source.count("InvocationScope.begin") >= 2, "both spawn seams must open a scope"
    assert "INTEGRAL" not in source  # the lifecycle is not a capability flag
    module = ROOT / "adverge" / "runner" / "invocation.py"
    assert module.exists()
    assert "def begin" in module.read_text(encoding="utf-8")
