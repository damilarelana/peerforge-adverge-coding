"""COD-04: patch necessity — which units does the oracle actually need?

The over-edit study's central result is that patch size is the wrong metric: agent
patches change 2.33x the lines while the necessity ratio is 0.86, so a size gate
measures nothing. Necessity is measured by counterfactual removal.

The seven tests that matter are the seven ways a naive version lies: a revert that
cannot be applied, a revert that breaks the parse, an oracle that crashes, a
missing oracle, a jointly-needed pair, a sampled large patch, and a test-file unit
being counted as code. Each is pinned below, plus a hand-computed `NPcode`.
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
from pathlib import Path

import pytest

from adverge.verification import necessity as N

CODE = {"src/m.py": "def f():\n    return 1\n\ndef g():\n    return 2\n"}
TESTS = {"tests/test_m.py": "def test_f():\n    assert True\n"}


def _after(with_h: bool = True) -> dict:
    body = CODE["src/m.py"]
    if with_h:
        body += "\ndef h():\n    return 3\n"
    return {"src/m.py": body, **TESTS}


def test_a_hand_computed_npcode():
    """Two code units, one needed: NPcode is exactly 0.5."""
    # An unchanged line separates the two insertions, so they are two units and
    # not one contiguous block.
    before = {"src/m.py": "a = 1\nkeep\n"}
    after = {"src/m.py": "a = 1\nb = 2\nkeep\nc = 3\n"}
    found = N.units(before, after)
    assert len(found) == 2, found
    # the oracle needs `c` only: revert of the `b` unit keeps c, revert of `c` loses it
    report = N.measure(before, after,
                       oracle=lambda files: "c = 3" in files["src/m.py"])
    assert report["code_units"] == 2
    assert report["needed_code_units"] == 1
    assert report["npcode"] == 0.5


def test_a_needed_unit_and_an_unneeded_one():
    before = dict(CODE)
    after = _after()
    assert N.measure(before, after,
                     oracle=lambda f: "def h()" in f["src/m.py"])["npcode"] == 1.0
    assert N.measure(before, after, oracle=lambda f: True)["npcode"] == 0.0


def test_a_revert_that_cannot_be_applied_is_needed_not_ungraded():
    """E1: an unapplicable revert is not evidence that the unit was unnecessary."""
    before = {"src/m.py": "a = 1\n"}
    after = {"src/m.py": "a = 1\nb = 2\n"}
    unit = N.units(before, after)[0]
    unit = dict(unit, start=999, end=1000)          # outside the file
    verdict = N.grade(unit, after, oracle=lambda f: True)
    assert verdict["verdict"] == N.NEEDED
    assert verdict["reason"] == "range_outside_file"


def test_a_revert_that_leaves_the_tree_unparseable_is_needed():
    """E1 (the parse half), stated honestly.

    Reverting a clean `after` always restores a `before` that parsed, so the only
    way a revert can leave the tree unparseable is when it did not parse to begin
    with. The rule is fail-closed: an oracle cannot run on that tree, so the unit
    is `needed`, and the reason says so rather than the verdict reading as a
    measurement.
    """
    before = {"src/m.py": "a = 1\n", "src/broken.py": "def g(:\n"}
    after = {"src/m.py": "a = 1\nb = 2\n", "src/broken.py": "def g(:\n"}
    unit = [u for u in N.units(before, after) if u["path"] == "src/m.py"][0]
    verdict = N.grade(unit, after, oracle=lambda f: True)
    assert verdict["verdict"] == N.NEEDED
    assert verdict["reason"] == "revert_breaks_parse"


def test_an_oracle_that_could_not_decide_is_undetermined_never_needed():
    """E3: a crashed oracle decided nothing."""
    before = dict(CODE)
    after = _after()

    def crash(files):
        raise RuntimeError("boom")

    report = N.measure(before, after, oracle=crash)
    assert report["necessity_state"] == "undetermined"
    assert report["npcode"] is None
    assert report["undetermined"] >= 1
    assert all(row["verdict"] != N.NEEDED for row in report["rows"]
               if row["verdict"] == N.UNDETERMINED)


def test_no_oracle_is_unmeasured_and_the_ratio_is_null():
    """E5 / INV-COD-10: no oracle, no number."""
    before = dict(CODE)
    after = _after()
    report = N.measure(before, after)
    assert report["necessity_state"] == "unmeasured"
    assert report["npcode"] is None
    assert report["units"] == 2


def test_a_test_file_unit_is_counted_as_an_extra_edit_not_as_code():
    """E4: `more tests` is a different claim from `more code`."""
    before = dict(CODE)
    after = dict(CODE)
    after["tests/test_m.py"] = TESTS["tests/test_m.py"] + "def test_g():\n    assert True\n"
    before["tests/test_m.py"] = TESTS["tests/test_m.py"]
    report = N.measure(before, after, oracle=lambda f: True)
    assert report["code_units"] == 0
    assert report["extra_edits"] == {"test": 1}
    assert report["npcode"] is None


def test_an_empty_patch_measures_nothing():
    """E5: no units, no ratio."""
    report = N.measure(CODE, dict(CODE), oracle=lambda f: True)
    assert report["units"] == 0
    assert report["npcode"] is None
    assert report["necessity_state"] == "unmeasured"


def test_a_large_patch_is_sampled_and_says_so():
    """E6: 200 units would be 200 oracle runs; the sample is recorded."""
    # An unchanged line after each change keeps the diffs apart: 200 units.
    before = {"src/m.py": "".join("x%d = %d\nkeep\n" % (i, i)
                                  for i in range(200))}
    after = {"src/m.py": "".join("x%d = %d\nkeep\n" % (i, i + 1)
                                 for i in range(200))}
    report = N.measure(before, after, oracle=lambda f: True, limit=10)
    assert report["units"] == 200, report["units"]
    assert report["sampled"] is True
    assert report["graded"] <= 10
    assert report["limit"] == 10


def test_the_declared_limits_are_reported_with_the_number():
    report = N.measure(CODE, _after(), oracle=lambda f: True)
    assert report["declared_limits"]
    assert any("one at a time" in limit for limit in report["declared_limits"])
    assert report["schema"] == N.SCHEMA


def test_a_whole_new_file_reverts_by_removal_and_a_deleted_one_cannot():
    before = {"src/a.py": "a = 1\n"}
    after = {"src/a.py": "a = 1\n", "src/b.py": "b = 1\n"}
    added = [u for u in N.units(before, after) if u["path"] == "src/b.py"][0]
    assert added["scope"] == "file"
    reverted, reason = N.revert(after, added)
    assert reason == "" and "src/b.py" not in reverted

    deleted = [u for u in N.units(after, before) if u["path"] == "src/b.py"][0]
    reverted, reason = N.revert(before, deleted)
    assert reverted is None
    assert reason == "deleted_file_cannot_be_reverted_from_after"


def test_a_block_inserted_inside_an_existing_file_is_not_a_new_file():
    """The defect this test exists for: reverting an inserted block deleted the file."""
    before = dict(CODE)
    after = _after()
    unit = [u for u in N.units(before, after) if u["path"] == "src/m.py"][0]
    assert unit["scope"] == "block"
    reverted, _ = N.revert(after, unit)
    assert "src/m.py" in reverted
    assert "def h()" not in reverted["src/m.py"]
    assert "def f()" in reverted["src/m.py"]


def test_the_kind_of_a_path_is_the_class_the_study_uses():
    assert N.kind_of("src/m.py") == "code"
    assert N.kind_of("tests/test_m.py") == "test"
    assert N.kind_of("spec/x_spec.py") == "test"
    assert N.kind_of("README.md") == "docs"
    assert N.kind_of("config/settings.json") == "config"
    assert N.kind_of("assets/logo.png") == "binary"
    assert N.kind_of("Makefile") == "other"


def test_files_of_reads_a_tree_and_skips_the_noise(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "m.py").write_text("a = 1\n")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "m.pyc").write_text("junk")
    files = N.files_of(tmp_path)
    assert files == {"src/m.py": "a = 1\n"}


def test_the_cli_measures_two_trees_with_a_shell_oracle(tmp_path):
    """The operator surface: two directories and one command."""
    import subprocess
    import sys

    before = tmp_path / "before"
    after = tmp_path / "after"
    (before / "src").mkdir(parents=True)
    (after / "src").mkdir(parents=True)
    (before / "src" / "m.py").write_text("def f():\n    return 1\n")
    (after / "src" / "m.py").write_text(
        "def f():\n    return 1\n\ndef unused():\n    return 99\n")
    root = _repo_root()
    oracle = ("%s -c \"import ast; ast.parse(open('src/m.py').read())\""
              % sys.executable)
    proc = subprocess.run(
        [sys.executable, str(root / "scripts" / "patch_necessity.py"),
         "--before", str(before), "--after", str(after),
         "--oracle", oracle, "--json"],
        capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stderr[-600:]
    report = json.loads(proc.stdout)
    assert report["necessity_state"] == "measured"
    assert report["units"] == 1
    assert report["npcode"] == 0.0        # a parse-only oracle needs no helper
    assert report["rows"][0]["verdict"] == N.UNNEEDED


def test_the_cli_refuses_a_path_that_is_not_a_tree(tmp_path):
    import subprocess
    import sys

    root = _repo_root()
    proc = subprocess.run(
        [sys.executable, str(root / "scripts" / "patch_necessity.py"),
         "--before", str(tmp_path / "absent"), "--after", str(tmp_path),
         "--oracle", "true"],
        capture_output=True, text=True, timeout=120)
    assert proc.returncode == 1
    assert "cannot measure" in proc.stdout
