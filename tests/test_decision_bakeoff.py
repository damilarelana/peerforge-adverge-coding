"""Q19: explicit-label bake-off/calibration, no invented labels."""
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



import sys
from pathlib import Path

ROOT = _repo_root()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adverge.decision_core import bakeoff
from adverge.decision_core.backends import FakeBackend


def _img(tmp_path, name="x.png"):
    path = tmp_path / name
    path.write_bytes(b"image")
    return path


def test_bakeoff_scores_explicit_labels(tmp_path):
    backend = FakeBackend([{"answer": "yes", "confidence": 0.9}] * 4)
    report = bakeoff.run(backend, [{"image": _img(tmp_path, "a.png"), "expected": "yes"},
                                   {"image": _img(tmp_path, "b.png"), "expected": "no"}],
                         min_confidence=0.0)
    assert report["ok"] is True and report["cases"] == 2
    assert report["correct"] == 1
    assert report["accuracy"] == 0.5
    assert report["thresholds"] and "ece" in report["thresholds"][0]
    assert "not a general benchmark" in report["caveat"]


def test_missing_label_is_refused_not_guessed(tmp_path):
    report = bakeoff.run(FakeBackend([]), [{"image": _img(tmp_path)}])
    assert report["ok"] is False
    assert report["per_case"][0]["reason"] == "label_required"

def test_backend_failure_is_named_not_masked_as_a_missing_decision(tmp_path):
    report = bakeoff.run(FakeBackend(fail=True),
                         [{"image": _img(tmp_path), "expected": "yes"}])
    assert report["ok"] is False
    assert report["per_case"][0]["reason"].startswith("backend_error:")
