"""PART 365 gate: the provider registry names reachable, allowlisted endpoints.

The audit is a script (design/specs/audits/part365_refimpl/test_endpoints.py) so
it can also be run by hand while editing the registry; this wrapper is what the
suite runs, and what CHK-867 names. Both the exit code and the printed summary
are checked, because a script that fails early can still exit 1 with a partial
summary.
"""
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
import sys
from pathlib import Path

ROOT = _repo_root()
CHECKOUT = ROOT.parent.parent  # repository root: design/, .github, releases
AUDIT = CHECKOUT / "design" / "specs" / "audits" / "part365_refimpl" / "test_endpoints.py"


def _run():
    """Run the spec-fenced refimpl against a root that exposes both trees.

    The fixture predates the four-root split and resolves `design/specs/...` and
    `adverge/...` from a single root. Editing it would be a spec-fenced change
    (OPEN_GAPS §113 rule 7), so it runs in a scratch directory whose entries are
    the application root plus a `design` link to the checkout root.
    """
    import tempfile

    with tempfile.TemporaryDirectory(prefix="part365-") as tmp:
        scratch = Path(tmp)
        for entry in ROOT.iterdir():
            if entry.name == "design":
                continue
            try:
                (scratch / entry.name).symlink_to(entry)
            except OSError:
                continue
        (scratch / "design").symlink_to(CHECKOUT / "design")
        return subprocess.run([sys.executable, str(AUDIT), str(scratch)],
                              capture_output=True, text=True, cwd=str(scratch))


def test_part365_audit_passes_every_assertion():
    run = _run()
    assert run.returncode == 0, run.stdout + run.stderr
    assert "SUMMARY: 11/11" in run.stdout, run.stdout
    assert "FAIL" not in run.stdout, run.stdout


def test_part365_audit_names_the_corrected_rows():
    run = _run()
    for provider in ("amd-radeon", "nvidia-nim", "zai"):
        assert "PASS   %s endpoint" % provider in run.stdout, run.stdout


def test_part365_audit_fails_when_a_host_is_not_allowlisted(tmp_path):
    """The audit must fail, not warn, when a registry host cannot pass.

    A copy of the audit and the two files it reads are written to a sandbox
    with one allowlist entry removed; the run must exit non-zero and say which
    host is missing. Without this, a future edit could weaken the allowlist
    check and every other test here would still pass.
    """
    import re

    sandbox = tmp_path
    (sandbox / "design" / "specs" / "audits" / "part365_refimpl").mkdir(parents=True)
    (sandbox / "adverge" / "routing").mkdir(parents=True)

    spec = (CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md").read_text(
        encoding="utf-8")
    broken = spec.replace('"developer.amd.com.cn",\n        "integrate.api.nvidia.com",',
                          '"integrate.api.nvidia.com",', 1)
    assert broken != spec, "the sandbox could not remove the allowlist entry"
    (sandbox / "design" / "specs" / "peerforge-adverge-v9.10-spec.md").write_text(
        broken, encoding="utf-8")
    (sandbox / "adverge" / "routing" / "provider_catalog.py").write_text(
        (ROOT / "adverge" / "routing" / "provider_catalog.py").read_text(encoding="utf-8"),
        encoding="utf-8")
    script = (sandbox / "design" / "specs" / "audits" / "part365_refimpl"
              / "test_endpoints.py")
    script.write_text(AUDIT.read_text(encoding="utf-8"), encoding="utf-8")

    run = subprocess.run([sys.executable, str(script), str(sandbox)],
                         capture_output=True, text=True)
    assert run.returncode != 0, run.stdout
    assert "developer.amd.com.cn" in run.stdout, run.stdout
    assert re.search(r"SUMMARY: \d+/11", run.stdout), run.stdout
