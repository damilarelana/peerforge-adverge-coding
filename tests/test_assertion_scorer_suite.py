"""VER-5-R1: the suite number is the whole suite, and the count is the real one.

`score_file` keeps `grades[:50]` as a readable sample. `score_suite` used to
average over that sample, so a test file whose strong assertions came first
reported 3.0 for a true average of 2.0 and passed the `assertion_strength >= 2.5`
gate in `adverge/convergence.py`. These four tests pin the repair:

* the reported average is the arithmetic mean over every assertion;
* file order does not change it;
* `assertions` is the true count, so a caller can enforce a baseline floor;
* a file without assertions contributes nothing, exactly as before.

The fourth property matters because an average can be raised by *deleting* a
weak assertion. A scorer cannot forbid that; reporting the true count lets the
verify phase compare against a baseline (recorded in the improvement plan).
"""
from __future__ import annotations

from adverge.subsystems.assertion_scorer import score_file, score_suite

STRONG = "def test_s{i}():\n    a = 1\n    assert a == 1\n"  # weight 3
WEAK = "def test_w{i}():\n    assert True\n"                # weight 1


def _suite(tmp_path, name, body):
    tests = tmp_path / "tests"
    tests.mkdir(parents=True)
    (tests / name).write_text(body, encoding="utf-8")
    return tests


def test_suite_average_covers_every_assertion_not_a_fifty_item_sample(tmp_path):
    body = "".join(STRONG.format(i=i) for i in range(60))
    body += "".join(WEAK.format(i=i) for i in range(60))
    tests = _suite(tmp_path, "test_mixed.py", body)
    suite = score_suite(tests)
    # 60x3 + 60x1 over 120 assertions == 2.0. The old code read 3.0 here.
    assert suite["assertion_strength"] == 2.0
    assert suite["assertions"] == 120
    assert suite["assertion_strength"] < 2.5  # the gate must refuse


def test_suite_average_is_order_invariant(tmp_path):
    strong = "".join(STRONG.format(i=i) for i in range(60))
    weak = "".join(WEAK.format(i=i) for i in range(60))
    first = score_suite(_suite(tmp_path / "a", "test_sw.py", strong + weak))
    second = score_suite(_suite(tmp_path / "b", "test_ws.py", weak + strong))
    assert first["assertion_strength"] == second["assertion_strength"] == 2.0


def test_score_file_keeps_the_readable_sample_and_adds_the_exact_sum(tmp_path):
    body = "".join(STRONG.format(i=i) for i in range(120))
    tests = _suite(tmp_path, "test_many.py", body)
    one = score_file(tests / "test_many.py")
    assert one["assertions"] == 120
    assert len(one["grades"]) == 50          # the sample is unchanged
    assert one["grade_sum"] == 360           # the exact sum is available
    assert one["average"] == 3.0


def test_a_file_without_assertions_does_not_dilute_the_suite(tmp_path):
    tests = _suite(tmp_path, "test_strong.py", STRONG.format(i=0))
    (tests / "test_empty.py").write_text("def test_nothing():\n    pass\n",
                                        encoding="utf-8")
    suite = score_suite(tests)
    assert suite["assertion_strength"] == 3.0
    assert suite["assertions"] == 1
    assert suite["files"]["test_empty.py"]["average"] == 0.0


def test_an_empty_suite_reports_no_measurement_rather_than_zero_strength(tmp_path):
    tests = tmp_path / "tests"
    tests.mkdir()
    suite = score_suite(tests)
    assert suite["assertions"] == 0
    assert suite["assertion_strength"] == 0.0
    assert suite["files"] == {}
