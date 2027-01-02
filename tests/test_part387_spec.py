"""PART 387 gate: the provisioned toolchain and the shared artefact."""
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
INV_DEF = re.compile(r"^\|\s*(INV-\d+)\s*\|", re.M)
def _sibling(repo, relative):
    """Sibling path in either layout: seven four-root repos and the old tree."""
    base = SIBLINGS / repo
    for candidate in (base / relative, base / "development" / "code" / relative,
                      base / "design" / "specs" / "legacy" / Path(relative).name):
        if candidate.exists():
            return candidate
    return base / relative


REPOS = ("peerforge-adverge-research", "peerforge-adverge-coding",
         "job-search", "supervisor-prep", "exam-prep/study-prep")


def _text() -> str:
    return LIVE.read_text(encoding="utf-8")


def _part() -> str:
    text = _text()
    start = text.index("# PART 387 —")
    after = text.find("# PART ", start + 1)
    return text[start:] if after == -1 else text[start:after]


def test_part_387_is_present_and_its_marker_precedes_the_heading():
    text = _text()
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 387
    header = "\n".join(text.splitlines()[:6])
    scope = re.search(r"Parts 0–(\d+)", header)
    assert scope and int(scope.group(1)) >= 387
    marker = text.index("# END-SPEC ADDENDUM — PART 387")
    heading = text.index("# PART 387 —")
    assert marker < heading
    assert text[:heading].count("# END-SPEC ADDENDUM — PART 387") == 1


def test_allocation_and_contiguous_ids():
    part = _part()
    assert "PART 387; INV-5578..5595 (18)" in part
    assert "**Next free:** PART 388 · INV-5596 · CHK-1043." in part
    ids = [int(re.sub(r"\D", "", ident)) for ident in INV_DEF.findall(part)]
    assert ids == list(range(5578, 5596)), ids


def test_no_placeholder_tokens():
    part = _part()
    for token in ("TODO", "FIXME", "TBD", "STUB"):
        assert token not in part


def test_archive_is_byte_identical():
    assert LIVE.read_bytes() == ARCHIVE.read_bytes()


def test_the_toolchain_resolution_and_project_files_are_shipped():
    src = (ROOT / "adverge/phases/language_verify.py").read_text(encoding="utf-8")
    for token in ("TOOLCHAIN_ROOTS", '".toolchains"', '"go"',
                  "def _go_layout(", "def _rust_layout(", "def _ensure_cargo_manifest(",
                  "def _rust_coverage(", "cargo-llvm-cov", "llvm-cov",
                  "def _which("):
        assert token in src, token
    script = ROOT / "scripts/ensure_toolchains.sh"
    assert script.is_file()
    text = script.read_text(encoding="utf-8")
    assert "--install" in text
    assert "cargo-llvm-cov" in text
    assert "typescript" in text and "@types/node" in text


def test_the_shared_artefact_and_its_pin_are_shipped():
    tool = ROOT / "scripts/shared_artefact.py"
    assert tool.is_file()
    assert "mtime=0" in tool.read_text(encoding="utf-8")
    pin = json.loads((ROOT / "config/shared_manifest.json").read_text())
    assert set(pin["files"]) == {
        "config/local_model_policy.json", "config/free_model_pools.json",
        "scripts/local_model_policy.py", "scripts/gpu_lease.py",
        "tests/test_gpu_lease.py"}
    build = (ROOT / "scripts/build_deb.sh").read_text(encoding="utf-8")
    assert "shared_artefact.py\" check --manifest" in build
    assert "config/shared_manifest.json" in build
    # Clean-up: operator trees are no longer staged wholesale, so the old
    # per-file exclusion list is gone; the guarantee is now structural.
    assert "for d in ledger" not in build
    assert "for d in data" not in build
    assert 'mkdir -p "$APP/tasks" "$APP/ledger"' in build


def test_the_five_trees_carry_the_shared_bytes():
    for relative in ("scripts/gpu_lease.py", "tests/test_gpu_lease.py",
                     "config/free_model_pools.json", "config/shared_manifest.json"):
        digests = set()
        for repo in REPOS:
            path = _sibling(repo, relative)
            assert path.is_file(), (repo, relative)
            digests.add(path.read_bytes())
        assert len(digests) == 1, relative


def test_the_test_map_names_the_gate_file():
    part = _part()
    assert "tests/test_part387_spec.py" in part
    assert "tests/test_language_verify.py" in part
