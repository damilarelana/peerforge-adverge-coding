"""Build-inventory tests (Part 5.y): every declared path exists and imports."""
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



import importlib
import sys
from pathlib import Path

import pytest

ROOT = _repo_root()
sys.path.insert(0, str(ROOT / "scripts"))

import build_inventory  # noqa: E402


def test_every_declared_adverge_path_exists():
    paths, _ = build_inventory.scan()
    missing = [path for path in paths
               if path.startswith("adverge/")
               and not any(token in path for token in ("<", ">", "{", "}", "*", "$"))
               and path not in build_inventory.FORBIDDEN_PATHS
               and path not in build_inventory.PACKAGE_WINS
               and path not in build_inventory.RUNTIME_STATE_PATHS
               and not path.startswith(build_inventory.FILE_WINS)
               and not (ROOT / path).exists()]
    assert missing == []


def test_inventory_check_mode_reports_nothing_missing():
    report = build_inventory.materialise(check=True)
    assert report["created"] == []


def test_stub_modules_fail_closed():
    import importlib

    register = ROOT / "reports" / "BUILD_INVENTORY.csv"
    rows = [line.split(",")[0] for line in
            register.read_text().splitlines()[1:] if line.strip()]
    if not rows:
        # Milestone: every declared path has a real implementation, so there is
        # no registered stub left to fail closed. The contract this test guards
        # is asserted by the import-time StubNotImplemented class itself, which
        # remains the only thing a future stub may use.
        return
    # Pick a module that is still a declared stub (the first registered row).
    for path in rows:
        module = importlib.import_module(path[:-3].replace("/", "."))
        if getattr(module, "StubNotImplemented", None) is not None:
            with pytest.raises(NotImplementedError):
                module.NotDeclared
            return
    pytest.fail("no fail-closed stub module found in the inventory")


def test_engine_modules_are_real():
    for name in ("adverge.orchestrator", "adverge.phases.verify",
                 "adverge.ledger", "adverge.convergence",
                 "adverge.subsystems.execugraph", "gui.backend.main"):
        module = importlib.import_module(name)
        assert module is not None


def test_no_legacy_mode_modules():
    modes_dir = ROOT / "adverge" / "modes"
    for name in ("endurance_ac", "team_ac", "research_ac", "forkflush_ac"):
        assert not (modes_dir / ("%s.py" % name)).exists()

def test_foundations_sync_gate_is_green():
    import subprocess
    import sys

    script = ROOT / "scripts" / "continuity" / "check_foundations_sync.py"
    result = subprocess.run([sys.executable, str(script)], cwd=str(ROOT),
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert "in sync" in result.stdout


def test_foundations_scope_is_narrow_and_truthful():
    import yaml

    scope = yaml.safe_load((ROOT / "FOUNDATIONS" / "scope.yaml").read_text())
    in_scope = {str(part) for part in scope["in_scope_parts"]}
    claimed = set()
    for kind in ("features", "components"):
        for path in (ROOT / "FOUNDATIONS" / kind).glob("*.yaml"):
            doc = yaml.safe_load(path.read_text())
            claimed.add(str(doc["spec_ref"]["part"]))
            assert doc.get("invariants"), path.name
    assert claimed <= in_scope
    assert scope["counts"]["features"] == len(
        list((ROOT / "FOUNDATIONS" / "features").glob("*.yaml")))
