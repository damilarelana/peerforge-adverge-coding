"""PART 397 gate: the all-mode handoff record."""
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
    start = text.index("# PART 397 —")
    after = text.find("# PART ", start + 1)
    return text[start:] if after == -1 else text[start:after]


def test_part_397_is_present_and_the_banner_reaches_it():
    text = _text()
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 397
    header = "\n".join(text.splitlines()[:6])
    scope = re.search(r"Parts 0–(\d+)", header)
    assert scope and int(scope.group(1)) >= 397
    assert LIVE.read_bytes() == ARCHIVE.read_bytes()
    marker = text.index("# END-SPEC ADDENDUM — PART 397")
    heading = text.index("# PART 397 —")
    assert marker < heading
    assert text[:heading].count("# END-SPEC ADDENDUM — PART 397") == 1


def test_allocation_and_ids():
    part = _part()
    assert "PART 397; INV-5684 (1); CHK-1046 (1)" in part
    assert "**Next free after PART 397:** PART 398; INV-5685; CHK-1047." in part
    assert re.findall(r"^\|\s*(INV-\d+)\s*\|", part, re.M) == ["INV-5684"]
    assert re.findall(r"^\|\s*(CHK-\d+)\s*\|", part, re.M) == ["CHK-1046"]


def test_no_placeholder_tokens():
    for token in ("TODO", "FIXME", "TBD", "STUB"):
        assert token not in _part(), token


def test_the_generic_layer_is_the_one_the_part_names():
    from adverge.runner import mode_handoff

    assert (ROOT / "adverge" / "runner" / "mode_handoff.py").exists()
    assert (ROOT / "adverge" / "runner" / "handoff.py").exists()
    for name in ("prepare", "record_phase", "finish_result", "load",
                 "is_resumable", "resume_task_description"):
        assert callable(getattr(mode_handoff, name))
    assert "mode_handoff" in (ROOT / "adverge" / "orchestrator" / "__init__.py").read_text()
    assert "mode_handoff" in (ROOT / "adverge" / "modes" / "_common.py").read_text()


def test_the_record_is_bounded_and_never_a_transcript():
    from adverge.runner import mode_handoff as mh

    assert mh.MAX_BLOCK_BYTES <= 8192
    assert mh.FILE_NAME == "mode_handoff.json"
    assert "transcript" in mh.prompt_block({"goal": "g", "mode": "m"})
