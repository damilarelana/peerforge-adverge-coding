"""PART 389 gate: inferred layouts, region proxy, committed bundle, pins."""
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



import hashlib
import json
import re
from pathlib import Path

ROOT = _repo_root()
CHECKOUT = ROOT.parent.parent  # repository root: design/, .github, releases
SIBLINGS = ROOT.parent.parent.parent  # the workspace holding all five checkouts
LIVE = CHECKOUT / "design/specs/peerforge-adverge-v9.10-spec.md"
ARCHIVE = CHECKOUT / "design/specs/archive/peerforge-adverge-v9.10-spec.md"
PART_HEADING = re.compile(r"^# PART (\d+)\b", re.M)
INV_DEF = re.compile(r"^\|\s*(INV-\d+)\s*\|", re.M)
def _sibling(repo, relative):
    """Sibling path in either layout: seven four-root repos and the old tree."""
    base = SIBLINGS / repo
    for candidate in (base / relative, base / "development" / "code" / relative,
                      base / "design" / "specs" / "legacy" / Path(relative).name):
        if candidate.exists():
            return candidate
    return base / relative


BUNDLE_SHA = "f4d2fe1a365936e571dcd93fc3d50700a9eb4cfc1dbca5f679b34c6cb851d72b"


def _text() -> str:
    return LIVE.read_text(encoding="utf-8")


def _part() -> str:
    text = _text()
    start = text.index("# PART 389 —")
    after = text.find("# PART ", start + 1)
    return text[start:] if after == -1 else text[start:after]


def test_part_389_is_present_and_its_marker_precedes_the_heading():
    text = _text()
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 389
    header = "\n".join(text.splitlines()[:6])
    scope = re.search(r"Parts 0–(\d+)", header)
    assert scope and int(scope.group(1)) >= 389
    marker = text.index("# END-SPEC ADDENDUM — PART 389")
    heading = text.index("# PART 389 —")
    assert marker < heading
    assert text[:heading].count("# END-SPEC ADDENDUM — PART 389") == 1


def test_allocation_and_contiguous_ids():
    part = _part()
    assert "PART 389; INV-5623..5640 (18)" in part
    assert "**Next free:** PART 390 · INV-5641 · CHK-1043." in part
    ids = [int(re.sub(r"\D", "", ident)) for ident in INV_DEF.findall(part)]
    assert ids == list(range(5623, 5641)), ids


def test_no_placeholder_tokens():
    part = _part()
    for token in ("TODO", "FIXME", "TBD", "STUB"):
        assert token not in part


def test_archive_is_byte_identical():
    assert LIVE.read_bytes() == ARCHIVE.read_bytes()


def test_the_inferred_layouts_and_region_proxy_are_shipped():
    src = (ROOT / "adverge/phases/language_verify.py").read_text(encoding="utf-8")
    for token in ("def _go_workspace(", "go.work", "region_proxy",
                  "#[path =", "pub mod", "project_layout_ambiguous:rust_files"):
        assert token in src, token
    assert "line_fallback" not in src
    materialize = (ROOT / "adverge/phases/materialize.py").read_text(
        encoding="utf-8")
    assert "A declared Go package directory" in materialize


def test_the_bundle_is_committed_and_pinned():
    bundle = CHECKOUT / "releases/toolchains/peerforge-toolchains-9.10.32.tar.gz"
    assert bundle.is_file()
    digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
    assert digest == BUNDLE_SHA
    assert (CHECKOUT / "releases/toolchains/toolchains/toolchains.json").is_file()
    ensure = (ROOT / "scripts/ensure_toolchains.sh").read_text(encoding="utf-8")
    for token in ('TS_VERSION="7.0.2"', 'GO_VERSION="1.27.4"',
                  'CARGO_LLVM_COV_VERSION="0.9.2"', 'GO_SHA256=',
                  "--check", "BUNDLED="):
        assert token in ensure, token


def test_the_key_registry_is_consumed():
    assert (ROOT / "config/shared_signing_keys.json").is_file()
    assert (CHECKOUT / "ci/workflows/rust-nightly.yml").is_file()
    keys = json.loads((ROOT / "config/shared_signing_keys.json").read_text())
    assert keys["keys"][0]["status"] == "active"
    build = (ROOT / "scripts/build_deb.sh").read_text(encoding="utf-8")
    assert "--keys" in build and "--require-signature" in build
    assert "peerforge-toolchains" in build


def test_the_live_pipeline_reports_are_present():
    expected = {"job-search": (6, 6), "supervisor-prep": (7, 7),
                "exam-prep/study-prep": (6, 6)}
    for repo, (returned, total) in expected.items():
        report = json.loads(_sibling(
            repo, "docs/qa/LIVE_PIPELINES_2026-11-23.json").read_text())
        assert report["summary"]["returned"] == returned
        assert report["summary"]["total"] == total


def test_the_test_map_names_the_gate_file():
    part = _part()
    assert "tests/test_part389_spec.py" in part
    assert "tests/test_toolchain_bundle.py" in part
