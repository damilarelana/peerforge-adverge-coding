"""COD-13: a task test that is wrong can be overturned with a record.

The rule that shapes the module: **an adjudication never edits the test**
(INV-COD-20). The artefact under judgement is not the artefact a judgement may
change, or the next run grades something different from what the last one did.

`test_wrong` is the strongest claim, so it needs corroboration: a mutated solution
must be rejected by the test in question. A test that passes the mutation is not
catching what it claims to, which is the only defensible reason to overturn it —
and when the probe cannot run, the claim is refused rather than assumed.

`flaky` needs two runs (INV-COD-21): one run shows a test failed, not that it is
intermittent.
"""
from __future__ import annotations

import json

import pytest

from adverge.verification import reference as R


def test_the_bases_are_closed():
    assert R.BASES == ("test_wrong", "test_ambiguous", "environment", "flaky")
    assert R.adjudicate("c1", "failed", "vibes")["refused"] == "invalid_basis"


def test_a_recorded_adjudication_is_written_and_read_back(tmp_path):
    path = tmp_path / "adj.jsonl"
    row = R.adjudicate("case-1", "failed", "test_ambiguous", "checker-a",
                       evidence="two readings", path=path)
    assert row["state"] == "recorded" and row["basis"] == "test_ambiguous"
    assert R.adjudication_for("case-1", path=path)["checker"] == "checker-a"


def test_test_wrong_requires_a_probe():
    assert R.adjudicate("c1", "failed", "test_wrong")["refused"] == "probe_missing"


def test_test_wrong_requires_the_probe_to_agree(tmp_path):
    path = tmp_path / "adj.jsonl"
    refused = R.adjudicate("c1", "failed", "test_wrong", probe=lambda: False,
                           path=path)
    assert refused["refused"] == "probe_disagrees"
    assert not path.exists(), "a refused adjudication must not be written"


def test_a_probe_that_raises_is_a_refusal_not_a_pass():
    def boom():
        raise RuntimeError("mutant build failed")

    result = R.adjudicate("c1", "failed", "test_wrong", probe=boom)
    assert result["refused"] == "probe_error"
    assert result["detail"] == "RuntimeError"


def test_flaky_needs_more_than_one_run(tmp_path):
    path = tmp_path / "adj.jsonl"
    assert R.adjudicate("c1", "failed", "flaky", runs=1,
                        path=path)["refused"] == "insufficient_runs"
    assert R.adjudicate("c1", "failed", "flaky", runs=2, path=path)["basis"] == "flaky"


def test_the_test_file_is_never_touched(tmp_path):
    """INV-COD-20, asserted rather than promised."""
    test_file = tmp_path / "test_subject.py"
    body = "def test_one():\n    assert 1 == 1\n"
    test_file.write_text(body)
    before = test_file.read_bytes()
    R.adjudicate("test_subject.py::test_one", "failed", "environment", "chk",
                 path=tmp_path / "adj.jsonl")
    assert test_file.read_bytes() == before


def test_no_path_returns_the_row_without_writing_anything():
    """A dry run is available and silent, so a caller can inspect before recording."""
    row = R.adjudicate("c1", "failed", "environment", "chk")
    assert row["case_id"] == "c1" and "refused" not in row
    assert R.adjudication_for("c1") == {}


def test_the_last_adjudication_for_a_case_wins(tmp_path):
    path = tmp_path / "adj.jsonl"
    R.adjudicate("c1", "failed", "flaky", "a", runs=2, path=path)
    R.adjudicate("c1", "passed", "environment", "b", path=path)
    assert R.adjudication_for("c1", path=path)["checker"] == "b"


def test_a_malformed_line_does_not_lose_the_rest(tmp_path):
    path = tmp_path / "adj.jsonl"
    R.adjudicate("c1", "failed", "environment", "a", path=path)
    with path.open("a", encoding="utf-8") as handle:
        handle.write("{not json}\n")
    assert R.adjudication_for("c1", path=path)["checker"] == "a"


def test_grading_is_unchanged_by_the_new_surface():
    """The verdict still comes from the cases, not from an adjudication."""
    cases = [R.Case("a", 1.0, 1.0), R.Case("b", 2.0, 3.0)]
    result = R.grade(cases)
    assert result["passed"] == 1 and len(result["failed"]) == 1
    assert result["pass_rate"] == 0.5
