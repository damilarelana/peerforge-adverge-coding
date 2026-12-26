"""COD-08: a verification refusal is a decision with a code, and a decision is reviewable.

`BUDGET_STOPPED` was already modelled correctly — never "completed". The
*verification* refusal was a boolean, so a run that refused because its toolchain was
missing looked identical to one that refused because the patch was wrong. One of those
is a decision about the code; only that one can be mistaken.

Two rules carry the item:

* the kinds are **derived from the code**, never chosen by the caller (an
  `operational` refusal cannot be overturned, because the machine was the problem);
* the rate is computed only from reviewed rows, and is `null` when nothing was
  reviewed — `0.0` would claim nobody was wrong, which is a different fact.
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
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = _repo_root()
sys.path.insert(0, str(ROOT))

from adverge.verification import refusals as R  # noqa: E402


def test_the_codes_are_closed_and_classified():
    assert "verification_failed" in R.CODES and "proof_required" in R.CODES
    assert "toolchain_missing" in R.CODES and "oracle_timeout" in R.CODES
    with pytest.raises(R.RefusalError):
        R.record(Path("/tmp"), "not_a_code")


def test_overturnability_is_derived_not_passed_in(tmp_path):
    content = R.record(tmp_path, "verification_failed")
    operational = R.record(tmp_path, "toolchain_missing")
    assert content["kind"] == "content" and content["overturnable"] is True
    assert operational["kind"] == "operational" and operational["overturnable"] is False


def test_an_operational_refusal_cannot_be_reviewed(tmp_path):
    row = R.record(tmp_path, "toolchain_missing")
    with pytest.raises(R.RefusalError):
        R.adjudicate(tmp_path, row["refusal_id"], "wrong", "oracle_was_wrong", "c")


def test_a_content_refusal_can_be_overturned_with_a_basis(tmp_path):
    row = R.record(tmp_path, "proof_required")
    review = R.adjudicate(tmp_path, row["refusal_id"], "wrong",
                          "oracle_was_wrong", "reviewer-1")
    assert review["verdict"] == "wrong" and review["basis"] == "oracle_was_wrong"


def test_a_review_needs_a_checker_and_a_known_basis(tmp_path):
    row = R.record(tmp_path, "verification_failed")
    with pytest.raises(R.RefusalError):
        R.adjudicate(tmp_path, row["refusal_id"], "wrong", "oracle_was_wrong", "")
    with pytest.raises(R.RefusalError):
        R.adjudicate(tmp_path, row["refusal_id"], "wrong", "vibes", "c")
    with pytest.raises(R.RefusalError):
        R.adjudicate(tmp_path, row["refusal_id"], "maybe", "oracle_was_wrong", "c")


def test_the_rate_is_null_when_nothing_was_reviewed(tmp_path):
    R.record(tmp_path, "verification_failed")
    report = R.audit([tmp_path])
    assert report["false_refusal_rate"] is None
    assert report["unreviewed"] == 1 and report["reviewed"] == 0


def test_the_rate_counts_only_reviewed_rows(tmp_path):
    wrong = R.record(tmp_path, "verification_failed")
    R.record(tmp_path, "proof_required")
    R.adjudicate(tmp_path, wrong["refusal_id"], "wrong", "oracle_was_wrong", "c")
    report = R.audit([tmp_path])
    assert report["reviewed"] == 1 and report["wrong"] == 1
    assert report["false_refusal_rate"] == 1.0
    assert report["unreviewed"] == 1


def test_a_post_terminal_refusal_is_counted_but_not_joined(tmp_path):
    row = R.record(tmp_path, "verification_failed", stage="report")
    R.adjudicate(tmp_path, row["refusal_id"], "wrong", "oracle_was_wrong", "c")
    report = R.audit([tmp_path])
    assert report["post_terminal"] == 1 and report["reviewed"] == 0


def test_a_directory_without_refusals_is_foreign_not_empty(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    report = R.audit([empty, tmp_path / "absent"])
    assert report["refusals"] == 0
    assert report["foreign_ids"] == 1, "an absent directory is not a zero"


def test_the_audit_script_reports_the_rate_or_the_reason(tmp_path):
    task = tmp_path / "tasks" / "t1"
    task.mkdir(parents=True)
    R.record(task, "verification_failed")
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "refusal_audit.py"),
                           str(tmp_path / "tasks"), "--json"],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    report = json.loads(proc.stdout)
    assert report["refusals"] == 1 and report["false_refusal_rate"] is None


def test_budget_stopped_stays_unchanged():
    """The one refusal that was already modelled well must not regress."""
    from adverge.obs.contracts import budget_status
    state = budget_status(spent=11.0, cap=10.0)
    assert state["state"] == "BUDGET_STOPPED"
    assert state["completed"] is False
