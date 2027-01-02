"""PART 398 gate: the generated user-guide reference."""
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
    start = text.index("# PART 398 —")
    after = text.find("# PART ", start + 1)
    return text[start:] if after == -1 else text[start:after]


def test_part_398_is_recorded_and_the_banner_reaches_it():
    text = _text()
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 398
    header = "\n".join(text.splitlines()[:6])
    scope = re.search(r"Parts 0–(\d+)", header)
    assert scope and int(scope.group(1)) >= 398
    assert LIVE.read_bytes() == ARCHIVE.read_bytes()
    marker = text.index("# END-SPEC ADDENDUM — PART 398")
    heading = text.index("# PART 398 —")
    assert marker < heading
    assert text[:heading].count("# END-SPEC ADDENDUM — PART 398") == 1


def test_allocation_and_ids():
    part = _part()
    assert "PART 398; INV-5685 (1); CHK-1047 (1)" in part
    assert "**Next free after PART 398:** PART 399; INV-5686; CHK-1048." in part
    assert re.findall(r"^\|\s*(INV-\d+)\s*\|", part, re.M) == ["INV-5685"]
    assert re.findall(r"^\|\s*(CHK-\d+)\s*\|", part, re.M) == ["CHK-1047"]


def test_no_placeholder_tokens():
    for token in ("TODO", "FIXME", "TBD", "STUB"):
        assert token not in _part(), token


def test_the_generator_and_gate_are_the_ones_the_part_names():
    assert (ROOT / "scripts" / "user_guide_contract.py").exists()
    assert (ROOT / "tests" / "test_user_guide_contract.py").exists()
    assert (ROOT / "docs" / "user-guide" / "features.json").exists()
    assert (ROOT / "docs" / "user-guide" / "REFERENCE.md").exists()
    assert (ROOT / "docs" / "user-guide" / "reference.html").exists()
    assert 'href="reference.html"' in (ROOT / "docs" / "user-guide" / "index.html").read_text()
