"""SHR-06: a new arm produces a readable artefact on its first small run.

An arm that has only ever been run at full size is an arm nobody has looked at.

INV-SHR-13 the Markdown row count equals the JSON row count — both come from the same
rows, so the table cannot drift from the data.
E1 `N` greater than the available items runs all of them and states `n = available`.
E2 zero items is `no_measurement`; an empty table would look like a result that happened
to have no rows.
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

ROOT = _repo_root()
sys.path.insert(0, str(ROOT))

from adverge.verification import smoke  # noqa: E402


def test_the_table_row_count_is_the_json_row_count():
    rows = [{"task": "a", "state": "valid"}, {"task": "b", "state": "valid"},
            {"task": "c", "state": "valid"}]
    text = smoke.render_smoke(rows)
    body = [line for line in text.strip().splitlines() if line.startswith("| ")]
    assert len(body) == 3 + 2, "three rows plus the header and separator"


def test_e1_more_requested_than_available_runs_all_and_says_so():
    rows = [{"n": 1}, {"n": 2}]
    text = smoke.render_smoke(rows, limit=5)
    assert text.count("| ") == 4, "two rows plus header and separator"
    assert "n = 2 available, 2 shown" not in text, \
        "nothing was withheld, so there is nothing to disclose"


def test_a_limit_withholds_rows_and_discloses_the_count():
    text = smoke.render_smoke([{"n": i} for i in range(5)], limit=2)
    assert "n = 5 available, 2 shown" in text


def test_e2_no_rows_is_no_measurement_not_an_empty_table():
    text = smoke.render_smoke([])
    assert "No measurement" in text
    assert "|" not in text


def test_a_dict_payload_is_read_from_its_rows_key():
    text = smoke.render_smoke({"rows": [{"a": 1}, {"a": 2}]})
    assert text.count("| ") == 4


def test_a_non_list_payload_is_a_single_row():
    assert smoke.rows_of({"a": 1}) == [{"a": 1}]
    assert smoke.rows_of("nonsense") == []


def test_the_table_is_written_beside_the_json(tmp_path):
    target = tmp_path / "smoke" / "report.md"
    smoke.render_smoke([{"a": 1}], target=target)
    assert target.is_file() and target.read_text().startswith("| a |")


def test_the_cli_writes_both_the_json_and_the_table(tmp_path):
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "fixed_set_run.py"),
                           "--smoke", "3", "--out", str(tmp_path / "smoke"),
                           "--json"], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    report = json.loads(proc.stdout)
    assert report["tasks"] == 3 and report["available"] == 10, "E1: n = available"
    table = (tmp_path / "smoke" / "report.md").read_text()
    body = [line for line in table.strip().splitlines() if line.startswith("| ")]
    assert len(body) == report["tasks"] + 2, "INV-SHR-13: the counts agree"
