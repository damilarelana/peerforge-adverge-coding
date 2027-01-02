"""Sanitation check — the web console control on Settings > Data.

The DOM assertions run through ``tests/settings_sanitize_dom_harness.mjs``, which
mounts the real Settings surface with a fake API and presses the visible
"Run sanitation check" control. The expected values live here.

The control is a scan: it calls the read-only route once, renders counts and
each group's keep/drop ids, and offers no apply or delete control.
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
import subprocess
from pathlib import Path

import pytest

ROOT = _repo_root()
SETTINGS_JS = ROOT / "gui" / "frontend" / "surfaces" / "surface-settings.js"
HARNESS = ROOT / "tests" / "settings_sanitize_dom_harness.mjs"
NODE = shutil.which("node")

KEEP = "/tmp/peerforge-tasks/t1/inputs/new.md"
DROP = "/tmp/peerforge-tasks/t1/inputs/old.md"

FIXTURES = {
    "populated": {
        "ok": True,
        "policy": "keep_newest",
        "counts": {"items": 2, "groups": 1, "relations": 0, "dropped": 1},
        "reclaimable": 21,
        "groups": [{
            "task": "t1",
            "group": "exact",
            "key": "sha256",
            "policy": "keep_newest",
            "keep": [KEEP],
            "drop": [{"id": DROP, "bytes": 21,
                      "reason": "keep_newest: another copy of the same content"}],
            "notify": [],
            "reclaimable": 21,
            "automatic": True,
        }],
        "applied": None,
    },
    "empty": {
        "ok": True,
        "policy": "keep_newest",
        "counts": {"items": 0, "groups": 0, "relations": 0, "dropped": 0},
        "reclaimable": 0,
        "groups": [],
        "applied": None,
    },
}


@pytest.fixture(scope="module")
def dom_snapshot(tmp_path_factory):
    if NODE is None:
        pytest.skip("node is not installed; the DOM harness needs node")
    tmp = tmp_path_factory.mktemp("sanitize_ui")
    fixtures_path = tmp / "fixtures.json"
    fixtures_path.write_text(json.dumps(FIXTURES), encoding="utf-8")
    result = subprocess.run([NODE, str(HARNESS), str(fixtures_path)],
                            cwd=str(ROOT), capture_output=True, text=True,
                            timeout=180)
    assert result.returncode == 0, result.stderr[-2000:]
    return json.loads(result.stdout)


def test_the_control_is_visible_and_read_only_before_any_scan(dom_snapshot):
    before = dom_snapshot["populated"]["before"]
    assert before["card"] is True, "the sanitation card did not mount"
    assert before["buttonText"] == "Run sanitation check"
    assert before["buttonDisabled"] is False
    assert before["noDeleteSentence"] is True
    assert before["hasApplyOrDeleteControl"] is False
    # A visible control that reads the corpus is the whole requirement: the
    # route must not be called until the operator presses it.
    assert "/system/sanitize?policy=keep_newest" not in before["requested"]
    assert before["tableHeaders"] == []


def test_the_scan_renders_counts_reclaimable_and_each_groups_ids(dom_snapshot):
    after = dom_snapshot["populated"]["after"]
    assert "/system/sanitize?policy=keep_newest" in after["requested"]
    assert after["noDeleteSentence"] is True
    assert after["hasApplyOrDeleteControl"] is False
    text = after["text"]
    # Counts: items / groups / relations / dropped and the reclaimable bytes.
    for needle in ("items", "2", "groups", "1", "relations", "0", "dropped",
                   "reclaimable", "21 B"):
        assert needle in text, needle
    # Each group's ids and its drop list, never a bare count.
    assert after["tableHeaders"] == ["Task", "Kind", "Keep", "Would drop",
                                     "Reclaimable"]
    assert after["tableRows"] == [["t1", "exact", KEEP, DROP, "21 B"]]


def test_the_scan_still_says_nothing_was_deleted(dom_snapshot):
    after = dom_snapshot["populated"]["after"]
    assert "Scan only: no trash, nothing deleted." in after["text"]
    # No second control appeared that could apply the policy.
    assert after["buttons"] == ["Run sanitation check"]


def test_the_empty_corpus_says_so_and_stays_read_only(dom_snapshot):
    after = dom_snapshot["empty"]["after"]
    assert "The corpus is empty" in after["text"]
    assert after["noDeleteSentence"] is True
    assert after["hasApplyOrDeleteControl"] is False
    assert after["tableHeaders"] == []
    assert after["buttons"] == ["Run sanitation check"]


def test_the_surface_names_the_read_only_route_and_the_no_trash_boundary():
    """Static guard: the control, the route path and the retention boundary are
    in the shipped surface, not only in the harness."""
    source = SETTINGS_JS.read_text(encoding="utf-8")
    assert "sanitation-check" in source
    assert "/system/sanitize?policy=keep_newest" in source
    assert "no trash, nothing deleted" in source
    assert "sanitizeGroups" in source and "reclaimable" in source
