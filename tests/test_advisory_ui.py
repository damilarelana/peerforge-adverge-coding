"""Q7/Q16/Q22: the coding Runs surface exposes the advisory review."""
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



from pathlib import Path

ROOT = _repo_root()
JS = ROOT / "gui" / "frontend" / "surfaces" / "surface-runs.js"
CSS = ROOT / "gui" / "frontend" / "shell" / "shell.css"
SERVER = ROOT / "gui" / "backend" / "main.py"


def test_the_artifact_card_has_the_advisory_control():
    text = JS.read_text(encoding="utf-8")
    assert "Review (advisory)" in text
    assert "/review" in text and "/review/decision" in text
    assert "Acknowledge" in text and "Dismiss" in text
    assert "Advisory only" in text
    assert "Accept artifact" not in text


def test_the_advisory_styles_are_carried():
    css = CSS.read_text(encoding="utf-8")
    for cls in (".pf-advisory {", ".pf-advisory-badge", ".pf-advisory-row"):
        assert cls in css


def test_the_server_routes_are_advisory_and_append_only():
    text = SERVER.read_text(encoding="utf-8")
    assert "/api/v3/result/{task_id}/review" in text
    assert "/review/decision" in text
    assert "advisory.review_svg" in text
    assert "advisory.record_decision" in text
    assert "advisory_reviews.jsonl" in text
