"""Part 144's `emit_event` spelling exists, and refuses to guess the scope.

Part 144 writes `emit_event("routing_update", {...})` and names no task directory. The
tree shipped the same behaviour under `emit(task_dir, event_type, **payload)`, so the
symbol the specification names did not exist — recorded in `docs/declared_not_built.json`
as a superseded path with that gap named.

A compatibility spelling is cheap; inventing a scope is not. The only ways to supply a
missing task directory are a module-level default or an environment guess, and both are
how telemetry lands in another task's log. So `task_dir` is keyword-only with no default:
a Part-144 caller can keep its shape, and cannot emit into nowhere.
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



import inspect
import json
import sys
from pathlib import Path

import pytest

ROOT = _repo_root()
sys.path.insert(0, str(ROOT))

from adverge import events as E  # noqa: E402


def test_both_spellings_write_the_same_stream(tmp_path):
    first = E.emit(tmp_path, "routing_update", decided="a")
    second = E.emit_event("routing_update", {"decided": "b"}, task_dir=tmp_path)
    # The sequence is monotonic per process, not guaranteed to restart at 1 for
    # each task directory (other tests in the same process may emit first).
    assert second["seq"] == first["seq"] + 1
    rows = [json.loads(line) for line in
            (tmp_path / "events.jsonl").read_text().splitlines()]
    assert [row["decided"] for row in rows] == ["a", "b"]
    assert [row["type"] for row in rows] == ["routing_update", "routing_update"]


def test_the_scope_is_required():
    with pytest.raises(TypeError):
        E.emit_event("routing_update", {})          # type: ignore[call-arg]


def test_the_scope_is_keyword_only():
    parameters = inspect.signature(E.emit_event).parameters
    assert parameters["task_dir"].kind is inspect.Parameter.KEYWORD_ONLY
    assert parameters["task_dir"].default is inspect.Parameter.empty


def test_a_payload_is_a_mapping_not_positional_noise():
    parameters = inspect.signature(E.emit_event).parameters
    assert list(parameters)[:2] == ["event_type", "payload"]
    assert parameters["payload"].default is None


def test_no_payload_is_allowed(tmp_path):
    row = E.emit_event("tick", task_dir=tmp_path)
    assert row["type"] == "tick" and row["seq"] >= 1


def test_telemetry_still_never_raises_into_the_caller(tmp_path):
    """The best-effort contract is unchanged: a bad path must not fail a run."""
    row = E.emit_event("tick", task_dir=tmp_path / "does" / "not" / "exist")
    assert row["type"] == "tick"


def test_the_register_names_the_gap_this_closes():
    register = json.loads((ROOT / "docs" / "declared_not_built.json")
                          .read_text(encoding="utf-8"))
    entry = next((row for row in register["entries"]
                  if row["path"] == "adverge/events.py"), None)
    assert entry is not None and entry["state"] == "superseded"
    assert "emit_event" in entry["why"]
