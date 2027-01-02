"""The deb payload must not carry private, design or development material."""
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



import subprocess
from pathlib import Path

ROOT = _repo_root()
CHECKOUT = ROOT.parent.parent  # repository root: design/, .github, releases
PREFIX = "opt/peerforge-adverge-coding/"
def _candidate_debs():
    """New staging first (releases/work, releases/v*), old dist/ as a fallback."""
    bases = [CHECKOUT / "releases" / "work"]
    bases += sorted((CHECKOUT / "releases").glob("v*"))
    bases.append(ROOT / "dist")
    found = [deb for base in bases if base.is_dir() for deb in base.glob("*.deb")]
    return sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)


CANDIDATES = _candidate_debs()
FORBIDDEN_ROOTS = {"design", "guidelines", "context", "tests", "FOUNDATIONS",
                    "Strata", "extracted_md", "preparation_materials",
                    "build", "models", "node_modules"}
# PART 387/388/389 (INV-5610) require the signed offline toolchain bundle to
# travel with the package; it is the only allowed dist/ content, never a deb.
ALLOWED_DIST_PREFIX = "dist/peerforge-toolchains"
STATE_DIRS = ("tasks/", "results/", "ledger/", "logs/")


def _payload():
    if not CANDIDATES:
        return None
    out = subprocess.run(["dpkg-deb", "-c", str(CANDIDATES[0])],
                         capture_output=True, text=True, check=True).stdout
    rels = []
    for line in out.splitlines():
        if not line.strip():
            continue
        path = line.split()[-1]
        path = path[2:] if path.startswith("./") else path
        if path.startswith(PREFIX) and path != PREFIX.rstrip("/"):
            rels.append(path[len(PREFIX):])
    return rels


def test_no_design_development_or_private_roots_in_payload():
    rels = _payload()
    if rels is None:
        return
    tops = {rel.split("/")[0] for rel in rels if rel and not rel.endswith("/")}
    assert not (tops & FORBIDDEN_ROOTS), sorted(tops & FORBIDDEN_ROOTS)


def test_no_pdf_or_state_files_ship():
    rels = _payload()
    if rels is None:
        return
    # User-guide PDFs are product documentation, not uploads.
    assert not [rel for rel in rels if rel.lower().endswith(".pdf")
                and not rel.startswith("docs/")]
    files = [rel for rel in rels if not rel.endswith("/")]
    assert not [rel for rel in files if rel.startswith(STATE_DIRS)]
    assert not [rel for rel in files if rel.startswith(
        ("adverge/knowledge/observations/", "adverge/knowledge/strategies/",
         "adverge/competence/cross_task_evidence.jsonl",
         "adverge/membership/withdrawals.json",
         "adverge/ledger/counterfactual_breaks.jsonl",
         "adverge/patterns/grown/failures.jsonl"))]


def test_no_development_verifiers_ship():
    rels = _payload() or []
    dev = [rel for rel in rels
           if rel.split("/")[-1].startswith(("test_", "verify_"))
           and rel.split("/")[-1] not in {"verify_trust_plane.py"}
           and rel.startswith(("scripts/", "tests/"))
           and "__pycache__" not in rel and not rel.endswith(".pyc")]
    assert not dev, dev

def test_dist_only_carries_the_signed_toolchain_bundle():
    rels = _payload() or []
    dist_files = [rel for rel in rels if rel.startswith("dist/") and not rel.endswith("/")]
    assert all(rel.startswith(ALLOWED_DIST_PREFIX) for rel in dist_files), dist_files
    assert not [rel for rel in rels if rel.endswith(".deb")]
