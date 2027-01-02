"""COD-09: coding's lesson → search → test loop.

Coding's memory is `adverge/memory/MEMORY_INDEX.yaml` and its ledger is
`adverge/ledger/`. Neither carried the search that would find the same mistake again,
so a lesson recorded there could be neither checked nor expired.

The index is prose, and the honest consequence is asserted rather than papered over:
its entries produce `scope: none` rows, the gate counts them as `skipped`, and
`--check` exits 0 on `INFO (nothing_searchable)`. Nothing to search is not a pass.
`--add` is the path for a lesson from a real fix.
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

from adverge.memory import lesson_recurrence as LR  # noqa: E402

SCRIPT = ROOT / "scripts" / "lesson_recurrence.py"


def test_code_shaped_evidence_becomes_a_real_pattern():
    row = LR.lesson_row("L1", ["    if retries > 3: give_up()"])
    assert row["scope"] == "tree"
    assert "retries" in row["pattern"]
    assert row["exclude"], "the search ledger cannot be searched by its own lesson"


def test_prose_evidence_is_declared_unsearchable_not_faked():
    row = LR.lesson_row("L1", ["the abstract should come before the results"])
    assert row["scope"] == "none" and row["reason"] == "lesson_is_prose"
    assert row["pattern"] == ""


def test_evidence_too_short_to_be_a_signal_is_refused():
    assert LR.lesson_row("L1", ["ok"]) is None
    assert LR.lesson_row("L1", []) is None


def test_the_pattern_is_escaped_so_it_cannot_be_a_surprise_regex():
    row = LR.lesson_row("L1", ["if a.b(c) == d[0]: boom()"])
    assert "\\." in row["pattern"] and "\\(" in row["pattern"]


def test_the_memory_index_is_read_and_every_entry_is_reachable(tmp_path):
    index = tmp_path / LR.INDEX
    index.parent.mkdir(parents=True, exist_ok=True)
    index.write_text(
        "version: 1\nentries:\n"
        "  - id: mem-001\n    title: t\n    category: testing\n"
        "    text: value equality weighs three, truthiness weighs two\n"
        "  - id: mem-002\n    title: u\n    text: the gate needs two point five\n")
    rows = LR.rows_from_index(tmp_path)
    assert [row["lesson_id"] for row in rows] == ["mem-001", "mem-002"]
    assert all(row["scope"] == "none" for row in rows)


def test_a_missing_index_is_no_lessons_not_an_error(tmp_path):
    assert LR.rows_from_index(tmp_path) == []


def test_emit_is_idempotent(tmp_path):
    path = tmp_path / "searches.jsonl"
    row = LR.lesson_row("L1", ["    if retries > 3: give_up()"])
    assert LR.emit([row], path) == 1
    assert LR.emit([row], path) == 0


def test_a_recurrence_fails_once_per_file_with_the_lines(tmp_path):
    for name in ("a.py", "b.py"):
        target = tmp_path / "adverge" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("x = 1\nif retries > 3: give_up()\n")
    result = LR.replay(tmp_path, [{"lesson_id": "L1", "scope": "tree",
                                   "pattern": "if retries > 3"}])
    assert LR.verdict(result)["status"] == "FAIL"
    files = {hit["file"]: hit for hit in result["matches"][0]["files"]}
    assert len(files) == 2
    assert files["adverge/a.py"]["lines"] == [2]


def test_a_clean_tree_passes(tmp_path):
    target = tmp_path / "adverge" / "a.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("x = 1\n")
    result = LR.replay(tmp_path, [{"lesson_id": "L1", "scope": "tree",
                                   "pattern": "never_present"}])
    assert LR.verdict(result) == {"status": "PASS", "reason": ""}


def test_a_prose_lesson_is_skipped_and_never_a_pass(tmp_path):
    result = LR.replay(tmp_path, [{"lesson_id": "L1", "scope": "none",
                                   "reason": "lesson_is_prose"}])
    assert result["skipped"][0]["reason"] == "lesson_is_prose"
    assert LR.verdict(result) == {"status": "INFO", "reason": "nothing_searchable"}


def test_an_invalid_spec_fails_without_a_partial_replay(tmp_path):
    result = LR.replay(tmp_path, [{"lesson_id": "L1", "scope": "tree",
                                   "pattern": "([unclosed"}])
    assert LR.verdict(result)["reason"] == "invalid_spec"


def test_a_missing_test_node_fails_the_gate(tmp_path):
    result = LR.replay(tmp_path, [{"lesson_id": "L1", "scope": "tree",
                                   "pattern": "never_present",
                                   "test": "tests/gone.py::test_x"}])
    assert LR.verdict(result)["reason"] == "test_missing"


def test_a_real_node_is_found():
    assert LR.node_exists(ROOT,
                          "tests/test_lesson_recurrence.py::"
                          "test_a_missing_test_node_fails_the_gate")
    assert not LR.node_exists(ROOT, "tests/test_lesson_recurrence.py::test_nope")


def test_render_names_the_file_and_the_line(tmp_path):
    target = tmp_path / "adverge" / "a.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("x = 1\nif retries > 3: give_up()\n")
    text = LR.render(LR.replay(tmp_path, [{"lesson_id": "L1", "scope": "tree",
                                           "pattern": "if retries > 3"}]))
    assert "RECURRED L1 in adverge/a.py" in text and "line(s): 2" in text


def test_the_cli_refuses_evidence_that_is_still_in_the_tree(tmp_path):
    """The evidence is the line that was removed, not the guard that names it."""
    root = tmp_path / "tree"
    (root / "tests").mkdir(parents=True)
    evidence = "    if " + "zz_live_probe" + "_token > 3: give_up()"
    (root / "tests" / "sample.py").write_text(evidence + "\n", encoding="utf-8")
    searches = tmp_path / "searches.jsonl"
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--add", "--evidence", evidence,
         "--root", str(root), "--searches", str(searches)],
        capture_output=True, text=True)
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "evidence_present" in proc.stderr
    assert not searches.exists() or not searches.read_text().strip()


def test_the_cli_add_emit_and_check(tmp_path):
    searches = tmp_path / "s.jsonl"
    # assembled from fragments: the gate scans this file too, and a lesson whose
    # evidence sat verbatim here would be found — correctly — as a recurrence
    evidence = "    if " + "zz_probe" + "_token_xyz > 3: give_up()"
    added = subprocess.run([sys.executable, str(SCRIPT), "--add",
                            "--evidence", evidence, "--searches", str(searches)],
                           capture_output=True, text=True)
    assert added.returncode == 0, added.stderr
    assert json.loads(searches.read_text().splitlines()[0])["scope"] == "tree"

    refused = subprocess.run([sys.executable, str(SCRIPT), "--add",
                              "--evidence", "ok",
                              "--searches", str(tmp_path / "o.jsonl")],
                             capture_output=True, text=True)
    assert refused.returncode == 2 and "no_recurrence_spec" in refused.stderr

    checked = subprocess.run([sys.executable, str(SCRIPT), "--check",
                              "--root", str(ROOT), "--searches", str(searches)],
                            capture_output=True, text=True)
    assert checked.returncode == 0, checked.stdout
    assert "Lesson recurrence:" in checked.stdout
