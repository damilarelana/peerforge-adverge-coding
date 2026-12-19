"""PART 395 gate: the integral Batch layer and the measured integral flag."""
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
INV_DEF = re.compile(r"^\|\s*(INV-\d+)\s*\|", re.M)
CHK_DEF = re.compile(r"^\|\s*(CHK-\d+)\s*\|", re.M)


def _text() -> str:
    return LIVE.read_text(encoding="utf-8")


def _part() -> str:
    text = _text()
    start = text.index("# PART 395 —")
    after = text.find("# PART ", start + 1)
    return text[start:] if after == -1 else text[start:after]


def test_part_395_is_present_and_the_banner_reaches_it():
    text = _text()
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 395
    header = "\n".join(text.splitlines()[:6])
    scope = re.search(r"Parts 0–(\d+)", header)
    assert scope and int(scope.group(1)) >= 395
    marker = text.index("# END-SPEC ADDENDUM — PART 395")
    heading = text.index("# PART 395 —")
    assert marker < heading
    assert text[:heading].count("# END-SPEC ADDENDUM — PART 395") == 1


def test_allocation_and_contiguous_ids():
    part = _part()
    assert "PART 395; INV-5682 (1); CHK-1044 (1)" in part
    assert "**Next free after PART 395:** PART 396; INV-5683; CHK-1045." in part
    assert INV_DEF.findall(part) == ["INV-5682"]
    assert CHK_DEF.findall(part) == ["CHK-1044"]


def test_no_placeholder_tokens():
    for token in ("TODO", "FIXME", "TBD", "STUB"):
        assert token not in _part(), token


def test_archive_is_byte_identical():
    assert LIVE.read_bytes() == ARCHIVE.read_bytes()


def test_the_layer_sets_integral_and_the_mode_uses_it():
    from adverge.orchestration.batch import INTEGRAL, BatchRunner
    from adverge.orchestration import capabilities

    assert INTEGRAL is True
    assert BatchRunner is not None
    row = capabilities.row("batch")
    assert row["integral"] is True
    assert "BatchRunner" in row["reason"]
    mode_source = (ROOT / "adverge" / "modes" / "swarm_batch.py").read_text(
        encoding="utf-8")
    assert "BatchRunner" in mode_source


def test_rsi_and_system_are_not_claimed():
    from adverge.orchestration import capabilities

    assert capabilities.row("rsi")["integral"] is True
    assert capabilities.row("system")["integral"] is True
