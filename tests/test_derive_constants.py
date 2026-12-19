"""SHR-07: every threshold is declared more than once, so the copies must agree.

The gate enforces `assertion_strength >= 2.5`. The same number is stated by the
scorer's docstring, by `adverge/policy/gates.yaml` (`G-ASSERTIONS`) and by
`adverge/config.json` (`modes.<mode>.verification.assertion_strength.min_average`).
Changing one and not the others is invisible today; `scripts/spec/derive_constants.py`
makes it loud.

These tests run the real tree once — the release gate — and then copy it into a
temporary root and break exactly one declaration at a time. A checker only ever
run against a healthy tree is indistinguishable from a checker that does nothing.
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



import json
import shutil
import sys
from pathlib import Path

ROOT = _repo_root()
sys.path.insert(0, str(ROOT / "scripts" / "spec"))

import derive_constants as dc  # noqa: E402

SOURCES = (dc.CONVERGENCE, dc.SCORER, dc.GATES, dc.CONFIG)


def _copy(tmp_path: Path) -> Path:
    for relative in SOURCES:
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, target)
    return tmp_path


def _rows(root: Path):
    return {row["check"]: row for row in dc.check(root)}


def _failures(root: Path):
    return {check: row["detail"] for check, row in _rows(root).items()
            if row["status"] == "FAIL"}


def test_the_three_thresholds_are_declared_consistently():
    rows = dc.check(ROOT)
    failures = [row for row in rows if row["status"] == "FAIL"]
    assert failures == [], failures
    by_id = {row["check"]: row for row in rows}
    assert by_id["assertion_strength"]["status"] == "PASS"
    assert by_id["assertion_strength"]["enforced"] == "2.5"
    assert by_id["assertion_strength"]["configured"] == "2.5"
    assert by_id["dead_code_lines"]["status"] == "PASS"
    # The cyclomatic ceiling is enforced and stated by the policy, and the config
    # declares no `complexity_max` at all: a recorded debt, not a pass.
    # Both debts were closed on 2026-11-27: the config now declares the ceiling
    # and a block for all eleven modes (the ten historical plus the opt-in AMS
    # phased mode), and the ledger is empty on purpose.
    assert by_id["cyclomatic_complexity"]["status"] == "PASS"
    assert by_id["coverage.verification_block"]["status"] == "PASS"
    assert dc.main(["--root", str(ROOT)]) == 0


def test_an_enforced_literal_that_disagrees_fails(tmp_path):
    root = _copy(tmp_path)
    path = root / dc.CONVERGENCE
    text = path.read_text(encoding="utf-8")
    assert ">= 2.5" in text
    path.write_text(text.replace(">= 2.5", ">= 3.0", 1), encoding="utf-8")
    assert "assertion_strength" in _failures(root)


def test_a_policy_value_that_disagrees_fails(tmp_path):
    root = _copy(tmp_path)
    path = root / dc.GATES
    text = path.read_text(encoding="utf-8")
    # only the G-ASSERTIONS row's value moves
    start = text.index("G-ASSERTIONS")
    head, tail = text[:start], text[start:]
    tail = tail.replace("value: 2.5", "value: 4.0", 1)
    path.write_text(head + tail, encoding="utf-8")
    assert "assertion_strength" in _failures(root)


def test_a_config_value_that_disagrees_with_itself_fails(tmp_path):
    root = _copy(tmp_path)
    path = root / dc.CONFIG
    document = json.loads(path.read_text(encoding="utf-8"))
    modes = document["modes"]
    first = next(name for name, block in modes.items()
                 if isinstance(block.get("verification"), dict))
    modes[first]["verification"]["assertion_strength"]["min_average"] = 1.0
    path.write_text(json.dumps(document, indent=2), encoding="utf-8")
    detail = _failures(root).get("assertion_strength", "")
    assert "disagrees with itself" in detail or "disagreement" in detail


def test_a_disappearing_literal_is_a_new_gap_not_a_silent_pass(tmp_path):
    """Remove the dead-code comparison entirely: the literal is gone, not zero."""
    root = _copy(tmp_path)
    path = root / dc.CONVERGENCE
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    kept = [line for line in lines if 'result.get("dead_code_lines"' not in line]
    assert len(kept) == len(lines) - 1, "the comparison line was not found once"
    path.write_text("".join(kept), encoding="utf-8")
    detail = _failures(root).get("dead_code_lines", "")
    assert "new_gap" in detail, detail


def test_closing_a_baselined_debt_without_editing_the_baseline_fails(tmp_path,
                                                                    monkeypatch):
    """The ledger is empty now, so the mechanism is exercised with a row put back."""
    root = _copy(tmp_path)
    path = root / dc.CONFIG
    document = json.loads(path.read_text(encoding="utf-8"))
    modes = document["modes"]
    first = next(name for name, block in modes.items()
                 if isinstance(block.get("verification"), dict))
    del modes[first]["verification"]["cyclomatic_complexity"]
    path.write_text(json.dumps(document, indent=2), encoding="utf-8")
    monkeypatch.setattr(dc, "BASELINE", dict(dc.BASELINE, absent=[
        "cyclomatic_complexity:config"]))
    detail = _failures(root).get("cyclomatic_complexity.config", "")
    assert "stale_baseline" in detail, detail


def test_losing_a_mode_verification_block_is_a_coverage_regression(tmp_path):
    root = _copy(tmp_path)
    path = root / dc.CONFIG
    document = json.loads(path.read_text(encoding="utf-8"))
    modes = document["modes"]
    first = next(name for name, block in modes.items()
                 if isinstance(block.get("verification"), dict))
    del modes[first]["verification"]
    path.write_text(json.dumps(document, indent=2), encoding="utf-8")
    detail = _failures(root).get("coverage.verification_block", "")
    assert "coverage_regressed" in detail, detail


def test_every_mode_declares_the_three_thresholds():
    document = json.loads((ROOT / dc.CONFIG).read_text(encoding="utf-8"))
    modes = document["modes"]
    # The ten historical mode blocks plus the opt-in AMS phased block (PART 488).
    assert len(modes) == 11
    for name, block in modes.items():
        verification = block["verification"]
        assert verification["assertion_strength"]["min_average"] == 2.5, name
        assert verification["dead_code_detection"]["max_lines"] == 5, name
        assert verification["cyclomatic_complexity"]["complexity_max"] == 15, name
    rows = _rows(ROOT)
    assert rows["coverage.verification_block"]["status"] == "PASS"
