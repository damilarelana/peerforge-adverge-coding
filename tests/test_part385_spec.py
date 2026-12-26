"""PART 385 gate: the GPU lease and the one local policy."""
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


REPOS = ("peerforge-adverge-research", "peerforge-adverge-coding",
         "job-search", "supervisor-prep", "exam-prep/study-prep")
POLICY_SHA = "3a9923cb981a4aa502d0a5582ac6fd0a7b346dc34165074e30ac4f8143306d10"


def _text() -> str:
    return LIVE.read_text(encoding="utf-8")


def _part() -> str:
    text = _text()
    start = text.index("# PART 385 —")
    after = text.find("# PART ", start + 1)
    return text[start:] if after == -1 else text[start:after]


def test_part_385_is_present_and_the_scope_has_advanced():
    text = _text()
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 385
    # The banner was "Parts 0–385" when this Part landed; PARTS appended after it
    # raise the range, so either form is evidence the scope included 385.
    header = "\n".join(text.splitlines()[:6])
    scope = re.search(r"Parts 0–(\d+)", header)
    assert scope and int(scope.group(1)) >= 385
    assert text.count("# PART 385 —") == 1


def test_allocation_and_contiguous_ids():
    part = _part()
    assert "PART 385; INV-5551..5562 (12)" in part
    assert "**Next free:** PART 386 · INV-5563 · CHK-1043." in part
    ids = [int(re.sub(r"\D", "", ident)) for ident in INV_DEF.findall(part)]
    assert ids == list(range(5551, 5563)), ids


def test_no_placeholder_tokens():
    part = _part()
    for token in ("TODO", "FIXME", "TBD", "STUB"):
        assert token not in part


def test_archive_is_byte_identical():
    assert LIVE.read_bytes() == ARCHIVE.read_bytes()


def test_the_policy_and_loader_are_the_shared_bytes():
    policy = ROOT / "config/local_model_policy.json"
    assert policy.is_file()
    assert hashlib.sha256(policy.read_bytes()).hexdigest() == POLICY_SHA
    assert (ROOT / "scripts/local_model_policy.py").is_file()
    data = json.loads(policy.read_text())
    assert data["active"] == {"engine": "ollama", "model": "minicpm5-2b:q4",
                              "context_window": 4096}
    assert data["strata"] == {"mode": "manual", "exclusive": True,
                              "context_window": 32768, "fallback": False}


def test_the_lease_is_shipped_and_the_spawner_uses_it():
    lease = ROOT / "scripts/gpu_lease.py"
    assert lease.is_file()
    text = lease.read_text(encoding="utf-8")
    for token in ("LOCK_EX", "LOCK_SH", "def classify_url", "47831",
                  "PEERFORGE_GPU_LEASE"):
        assert token in text, token
    spawner = (ROOT / "adverge/phases/agent_spawner.py").read_text(encoding="utf-8")
    assert "def _lease_for(" in spawner
    assert "with _lease_for(base, timeout):" in spawner
    assert "with urllib.request.urlopen(request, timeout=timeout)" in spawner


def test_the_other_four_trees_carry_the_same_bytes():
    for name, rel in (("policy", "config/local_model_policy.json"),
                      ("loader", "scripts/local_model_policy.py"),
                      ("lease", "scripts/gpu_lease.py")):
        ours = (ROOT / rel).read_bytes()
        for repo in REPOS:
            if repo == "peerforge-adverge-coding":
                continue
            other = _sibling(repo, rel).read_bytes()
            assert other == ours, (name, repo)


def test_the_test_map_names_the_gate_file():
    assert "tests/test_part385_spec.py" in _part()
