"""PART 390 gate: declared crate paths and the inferred Cargo workspace."""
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


def _text() -> str:
    return LIVE.read_text(encoding="utf-8")


def _part() -> str:
    text = _text()
    start = text.index("# PART 390 —")
    after = text.find("# PART ", start + 1)
    return text[start:] if after == -1 else text[start:after]


def test_part_390_is_present_and_its_marker_precedes_the_heading():
    text = _text()
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 390
    header = "\n".join(text.splitlines()[:6])
    scope = re.search(r"Parts 0–(\d+)", header)
    assert scope and int(scope.group(1)) >= 390
    marker = text.index("# END-SPEC ADDENDUM — PART 390")
    heading = text.index("# PART 390 —")
    assert marker < heading
    assert text[:heading].count("# END-SPEC ADDENDUM — PART 390") == 1


def test_allocation_and_contiguous_ids():
    part = _part()
    assert "PART 390; INV-5641..5649 (9)" in part
    assert "**Next free:** PART 391 · INV-5650 · CHK-1043." in part
    ids = [int(re.sub(r"\D", "", ident)) for ident in INV_DEF.findall(part)]
    assert ids == list(range(5641, 5650)), ids


def test_no_placeholder_tokens():
    part = _part()
    for token in ("TODO", "FIXME", "TBD", "STUB"):
        assert token not in part


def test_archive_is_byte_identical():
    assert LIVE.read_bytes() == ARCHIVE.read_bytes()


def test_the_crate_layout_and_workspace_are_shipped():
    materialize = (ROOT / "adverge/phases/materialize.py").read_text(
        encoding="utf-8")
    assert "crates/alpha/src/lib.rs" in materialize
    verify = (ROOT / "adverge/phases/language_verify.py").read_text(
        encoding="utf-8")
    for token in ("def _rust_crates(", "def _ensure_crate_manifest(",
                  "def _rust_workspace_mode(", "def _link_crate_dependencies(", "resolver = \\\"2\\\"",
                  "project_layout_ambiguous:rust_files"):
        assert token in verify, token
    assert 'result["layout"] = "workspace"' in verify


def test_a_refusal_is_still_named():
    part = _part()
    assert "project_layout_ambiguous:rust_files" in part


def test_the_test_map_names_the_gate_file():
    part = _part()
    assert "tests/test_part390_spec.py" in part
    assert "tests/test_language_verify.py" in part
