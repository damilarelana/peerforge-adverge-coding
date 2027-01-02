"""PART 388 gate: branch coverage, layouts and the offline bundle."""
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



import json
import re
from pathlib import Path

ROOT = _repo_root()
CHECKOUT = ROOT.parent.parent  # repository root: design/, .github, releases
SIBLINGS = ROOT.parent.parent.parent  # the workspace holding all five checkouts
LIVE = CHECKOUT / "design/specs/peerforge-adverge-v9.10-spec.md"
ARCHIVE = CHECKOUT / "design/specs/archive/peerforge-adverge-v9.10-spec.md"
PART_HEADING = re.compile(r"^# PART (\d+)\b", re.M)
def _sibling(repo, relative):
    """Sibling path in either layout: seven four-root repos and the old tree."""
    base = SIBLINGS / repo
    for candidate in (base / relative, base / "development" / "code" / relative,
                      base / "design" / "specs" / "legacy" / Path(relative).name):
        if candidate.exists():
            return candidate
    return base / relative


INV_DEF = re.compile(r"^\|\s*(INV-\d+)\s*\|", re.M)


def _text() -> str:
    return LIVE.read_text(encoding="utf-8")


def _part() -> str:
    text = _text()
    start = text.index("# PART 388 —")
    after = text.find("# PART ", start + 1)
    return text[start:] if after == -1 else text[start:after]


def test_part_388_is_present_and_its_marker_precedes_the_heading():
    text = _text()
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 388
    header = "\n".join(text.splitlines()[:6])
    scope = re.search(r"Parts 0–(\d+)", header)
    assert scope and int(scope.group(1)) >= 388
    marker = text.index("# END-SPEC ADDENDUM — PART 388")
    heading = text.index("# PART 388 —")
    assert marker < heading
    assert text[:heading].count("# END-SPEC ADDENDUM — PART 388") == 1


def test_allocation_and_contiguous_ids():
    part = _part()
    assert "PART 388; INV-5596..5612 (17)" in part
    assert "**Next free:** PART 389 · INV-5613 · CHK-1043." in part
    ids = [int(re.sub(r"\D", "", ident)) for ident in INV_DEF.findall(part)]
    assert ids == list(range(5596, 5613)), ids


def test_no_placeholder_tokens():
    part = _part()
    for token in ("TODO", "FIXME", "TBD", "STUB"):
        assert token not in part


def test_archive_is_byte_identical():
    assert LIVE.read_bytes() == ARCHIVE.read_bytes()


def test_branch_coverage_and_layout_guards_are_shipped():
    src = (ROOT / "adverge/phases/language_verify.py").read_text(encoding="utf-8")
    for token in ("+nightly", "--branch", "coverage_branch_source",
                  "region_proxy", "def _go_layout(",
                  "def _go_workspace(", "def _rust_layout("):
        assert token in src, token
    materialize = (ROOT / "adverge/phases/materialize.py").read_text(
        encoding="utf-8")
    for token in (".mod", ".work", "kind == \"support\" and not path"):
        assert token in materialize, token


def test_the_toolchain_bundle_and_signed_artefact_are_shipped():
    bundle = (ROOT / "scripts/toolchain_bundle.py").read_text(encoding="utf-8")
    for token in ("def build(", "def extract(", "def verify(", "mtime=0"):
        assert token in bundle, token
    ensure = (ROOT / "scripts/ensure_toolchains.sh").read_text(encoding="utf-8")
    assert "--from-bundle" in ensure
    artefact = (ROOT / "scripts/shared_artefact.py").read_text(encoding="utf-8")
    for token in ("def sign_archive(", "def verify_signature(",
                  "def write_registry(", "def read_registry("):
        assert token in artefact, token
    assert (ROOT / "config/shared_signing.pub").is_file()
    build = (ROOT / "scripts/build_deb.sh").read_text(encoding="utf-8")
    assert "--require-signature" in build
    assert "peerforge-toolchains" in build


def test_the_live_mode_probe_is_shipped_in_the_three_siblings():
    for repo in ("job-search", "supervisor-prep", "exam-prep/study-prep"):
        script = _sibling(repo, "scripts/live_mode_probe.py")
        assert script.is_file(), repo
        report = _sibling(repo, "docs/qa/LIVE_MODES_2026-11-23.json")
        assert report.is_file(), repo
        data = json.loads(report.read_text(encoding="utf-8"))
        assert data["summary"]["total"] >= 4
        assert data["summary"]["passed"] == data["summary"]["total"]


def test_the_test_map_names_the_gate_file():
    part = _part()
    assert "tests/test_part388_spec.py" in part
    assert "tests/test_toolchain_bundle.py" in part
