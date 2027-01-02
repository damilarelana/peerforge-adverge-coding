"""PART 386 gate: the enforced harness lease and the honest URL class."""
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
import multiprocessing as mp
import os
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
    start = text.index("# PART 386 —")
    after = text.find("# PART ", start + 1)
    return text[start:] if after == -1 else text[start:after]


def test_part_386_is_present_and_its_marker_precedes_the_heading():
    text = _text()
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 386
    marker = text.index("# END-SPEC ADDENDUM — PART 386")
    heading = text.index("# PART 386 —")
    assert marker < heading
    assert text[:heading].count("# END-SPEC ADDENDUM — PART 386") == 1


def test_allocation_and_contiguous_ids():
    part = _part()
    assert "PART 386; INV-5563..5577 (15)" in part
    assert "**Next free:** PART 387 · INV-5578 · CHK-1043." in part
    ids = [int(re.sub(r"\D", "", ident)) for ident in INV_DEF.findall(part)]
    assert ids == list(range(5563, 5578)), ids


def test_no_placeholder_tokens():
    part = _part()
    for token in ("TODO", "FIXME", "TBD", "STUB"):
        assert token not in part


def test_archive_is_byte_identical():
    assert LIVE.read_bytes() == ARCHIVE.read_bytes()


def test_the_five_leases_and_their_tests_are_the_same_bytes():
    lease_digests = set()
    test_digests = set()
    for repo in REPOS:
        lease_digests.add(hashlib.sha256(
            _sibling(repo, "scripts/gpu_lease.py").read_bytes()).hexdigest())
        test_digests.add(hashlib.sha256(
            _sibling(repo, "tests/test_gpu_lease.py").read_bytes()).hexdigest())
    assert len(lease_digests) == 1, lease_digests
    assert len(test_digests) == 1, test_digests


def test_the_url_class_is_about_this_machine():
    src = (ROOT / "scripts/gpu_lease.py").read_text(encoding="utf-8")
    for token in ("LOOPBACK_HOSTS", "HEAVY_HOSTS", "PEERFORGE_GPU_LEASE_LOCAL_HOSTS",
                  "PEERFORGE_GPU_LEASE_HEAVY_HOSTS", "def wrap_argv",
                  "def wrap_for_agent", "TIMEOUT_EXIT"):
        assert token in src, token
    assert '"strata" in host' not in src
    assert "if port in LOCAL_PORTS:\n        return LOCAL" not in src


def test_the_cli_harness_applies_the_lease_and_records_it():
    harness = (ROOT / "adverge/phases/cli_harness.py").read_text(encoding="utf-8")
    assert "def lease_wrap(" in harness
    assert harness.count("lease_wrap(argv, agent") >= 2
    assert '"gpu_lease"' in harness
    spawner = (ROOT / "adverge/phases/agent_spawner.py").read_text(encoding="utf-8")
    assert "lease_wrap" in spawner
    assert '"gpu_lease": str(outcome.get("gpu_lease") or lease_mode)' in spawner


def test_the_schema_declares_the_closed_set():
    schema = json.loads((ROOT / "adverge/config.schema.json").read_text())
    agent = schema["properties"]["agents"]["items"]
    assert agent["properties"]["gpu_lease"] == {"enum": ["", "local", "heavy"]}


def _heavy_holder(path: Path, ready, release):
    from scripts import gpu_lease

    with gpu_lease.acquire("heavy", 5, path):
        ready.set()
        release.wait(10)


def test_a_declared_harness_queues_while_a_heavy_lease_is_held(tmp_path: Path):
    from adverge.phases.cli_harness import run_in_worktree

    lock = tmp_path / "gpu.lock"
    marker = tmp_path / "ran"
    cwd = tmp_path / "work"
    cwd.mkdir()
    ctx = mp.get_context("fork")
    ready, release = ctx.Event(), ctx.Event()
    process = ctx.Process(target=_heavy_holder, args=(lock, ready, release))
    process.start()
    agent = {"command": "touch %s" % marker, "gpu_lease": "local"}
    old = os.environ.get("PEERFORGE_GPU_LEASE")
    old_allow = os.environ.get("PEERFORGE_GPU_LEASE_ALLOW_ENV")
    os.environ["PEERFORGE_GPU_LEASE"] = str(lock)
    os.environ["PEERFORGE_GPU_LEASE_ALLOW_ENV"] = "1"
    try:
        assert ready.wait(5)
        blocked = run_in_worktree(agent, "", cwd=cwd,
                                  workspace_dir=tmp_path / "ws", timeout=1)
        assert blocked["exit_code"] == 124, blocked
        assert blocked["gpu_lease"] == "local"
        assert not marker.exists()
    finally:
        release.set()
        process.join(5)
        if process.is_alive():
            process.terminate()
        if old is None:
            os.environ.pop("PEERFORGE_GPU_LEASE", None)
        else:
            os.environ["PEERFORGE_GPU_LEASE"] = old
        if old_allow is None:
            os.environ.pop("PEERFORGE_GPU_LEASE_ALLOW_ENV", None)
        else:
            os.environ["PEERFORGE_GPU_LEASE_ALLOW_ENV"] = old_allow
    allowed = run_in_worktree(agent, "", cwd=cwd,
                              workspace_dir=tmp_path / "ws2", timeout=5)
    assert allowed["exit_code"] == 0, allowed
    assert marker.exists()


def test_the_spawn_record_names_the_wrapper_and_the_mode(tmp_path: Path):
    from adverge.phases.agent_spawner import spawn_cli_agent

    cwd = tmp_path / "work"
    cwd.mkdir()
    result = spawn_cli_agent(
        {"id": "h", "command": "true", "gpu_lease": "local"},
        "step", "", cwd=cwd, task_dir=tmp_path / "task", timeout=5)
    assert result.ok, result.error
    assert result.meta["gpu_lease"] == "local"
    assert result.meta["command"][1].endswith("gpu_lease.py")


def test_an_undeclared_harness_is_not_wrapped(tmp_path: Path):
    from adverge.phases.cli_harness import lease_wrap

    argv, mode = lease_wrap(["true"], {"command": "true"}, 5)
    assert argv == ["true"] and mode == ""


def test_a_named_local_endpoint_is_leased_without_the_declaration(tmp_path: Path):
    from adverge.phases.cli_harness import lease_wrap

    argv, mode = lease_wrap(
        ["true"], {"command": "true", "api_base": "http://127.0.0.1:11434/v1"}, 5)
    assert mode == "local" and argv[argv.index("--") + 1:] == ["true"]
    argv, mode = lease_wrap(
        ["true"], {"command": "true", "api_base": "https://api.deepseek.com/v1"}, 5)
    assert mode == "" and argv == ["true"]
