#!/usr/bin/env python3
"""PART 380 — count agreement in the coding console.

The audit item was a sweep, not a style rule: every user-visible count in the
console rendered a literal ``(s)`` ("1 provider record(s)"), and a plural marker
beside a count of one is a copy defect an operator reads as carelessness. The
sweep replaced every one of them with a real singular/plural choice from
``PF.dom.plural``; this module is the gate that keeps the marker from coming
back and proves the helper decides the way the sentences expect.

The DOM assertions run through ``tests/part380_plural_harness.mjs``, which
mounts the shipped shell modules into a DOM small enough to understand and
prints one JSON snapshot. The expected values live here, not in the harness.

The allowlist below is deliberately small and by pattern, not by file: the only
literal ``(s)`` that is not a count is the ``http(s)`` URL-scheme alternation,
the JavaScript parameter named ``s`` in a callback, a clock helper's seconds
argument, and three render helpers applied to a loop variable named ``s``. Each
entry says why it is not a count, so a new occurrence cannot hide by joining a
crowded file.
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
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = _repo_root()
FRONTEND = ROOT / "gui/frontend"
HARNESS = ROOT / "tests/part380_plural_harness.mjs"

NODE = shutil.which("node")

#: (pattern, reason). Each regex is removed from a line before the line is
#: judged; an occurrence not matched here fails the sweep.
ALLOW = [
    (r"http\(s\)",
     "the URL-scheme alternation 'http(s)' — link text, never a count"),
    (r"function \(s\)",
     "a JavaScript function parameter named s in a list callback"),
    (r"pad2\(s\)|p2\(s\)",
     "a clock helper's seconds argument, not a count marker"),
    (r"(?:runCells|progressFlow|costBlock)\(s\)",
     "three render helpers applied to a loop variable named s"),
]


def _scan(paths):
    """[(relative path, line number, line)] of count markers that survive."""
    found = []
    for path in paths:
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if "(s)" not in line and "(es)" not in line:
                continue
            rest = line
            for pattern, _reason in ALLOW:
                rest = re.sub(pattern, "", rest)
            if "(s)" in rest or "(es)" in rest:
                found.append((path.relative_to(ROOT).as_posix(), number, line.strip()))
    return found


def test_t380_01_no_count_marker_in_the_console_sources():
    paths = sorted(FRONTEND.rglob("*.js")) + [ROOT / "index.html"]
    assert len(paths) >= 30, "the console source scan collapsed: %d files" % len(paths)
    markers = _scan(paths)
    assert not markers, (
        "a literal count marker is back; render it with PF.dom.plural(n, one, many) "
        "or add a justified allowlist entry in tests/test_part380_plural.py:\n"
        + "\n".join("  %s:%d  %s" % row for row in markers))


def test_t380_02_the_allowlist_is_only_non_count_uses():
    """The allowlist is a list of reasons, not a hole: each pattern must match
    at least one real line, or it is dead weight that could hide a count."""
    live = "\n".join(
        line for path in sorted(FRONTEND.rglob("*.js"))
        for line in path.read_text(encoding="utf-8").splitlines()
        if "(s)" in line or "(es)" in line)
    unused = [pattern for pattern, _reason in ALLOW if not re.search(pattern, live)]
    assert not unused, "unused allowlist pattern(s): %s" % unused


@pytest.fixture(scope="module")
def snapshot() -> dict:
    if NODE is None:
        pytest.skip("node is not installed")
    result = subprocess.run([NODE, str(HARNESS)], cwd=str(ROOT),
                            capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr[-2000:]
    return json.loads(result.stdout)


def test_t380_03_the_helper_agrees_for_zero_one_and_two(snapshot):
    seen = snapshot["plural"]
    assert seen["zero"] == "files", seen
    assert seen["one"] == "file", seen
    assert seen["two"] == "files", seen
    assert seen["numericString"] == "endpoint", seen
    assert seen["oneIs"] == "is" and seen["twoAre"] == "are", seen
    assert seen["oneWas"] == "was" and seen["zeroWere"] == "were", seen


def test_t380_04_the_timeline_renders_1_event_and_2_events(snapshot):
    seen = snapshot["timeline"]
    assert seen["one"] == [{"title": "bucket 0 · 1 event",
                            "aria": "bucket 0 · 1 event"}], seen["one"]
    assert seen["many"] == [
        {"title": "bucket 0 · 2 events", "aria": "bucket 0 · 2 events"},
        {"title": "bucket 1 · 5 events", "aria": "bucket 1 · 5 events"}
    ], seen["many"]
    assert "(s)" not in json.dumps(seen) and "(es)" not in json.dumps(seen)


def test_t380_05_every_swept_sentence_has_a_singular_and_a_plural_form():
    """A static backstop to the DOM harness: the sentences the sweep touched
    must carry both forms, so deleting one (or reverting to a literal) fails
    here even if no harness mounts that surface."""
    body = "\n".join(path.read_text(encoding="utf-8")
                     for path in sorted(FRONTEND.rglob("*.js")))
    required = [
        ('plural(picked.length, "model", "models")', "the provider selection receipt"),
        ('plural(rows.length, "model", "models")', "the fetched-model receipt"),
        ('plural(state.providers.length, "provider record", "provider records")',
         "the providers tab summary"),
        ('plural(total, "event", "events")', "the timeline bar title"),
        ('plural(r.checks.total, "deterministic check", "deterministic checks")',
         "the run outcome checks line"),
        ('plural(unreadable, "stored item", "stored items")', "the unreadable-reference empty state"),
        ('plural(blocked, "harness is", "harnesses are")', "the blocked-harness note"),
    ]
    missing = [why for literal, why in required if literal not in body]
    assert not missing, "count sites no longer agree with their count: %s" % missing
