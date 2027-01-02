"""Coding D1 first slice: final output + self-contained status figure."""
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

from adverge.output_manifest import validate
from adverge.run_artifacts import build


def test_run_artifacts_satisfy_the_shared_manifest_and_have_labels():
    rows = build("run-1", {"status": "completed", "mode": "swarm_solo",
                           "duration_ms": 1500, "tokens": {"total": 42},
                           "result_bytes": 10}, "# answer\n")
    assert len(rows) == 2
    for row in rows:
        assert validate(row)["ok"] is True, validate(row)
    figure = next(row for row in rows if row["mime"] == "image/svg+xml")
    assert "Run status" in figure["svg"]
    assert "completed" in figure["svg"]
    assert "Run run-1" in figure["svg"]
    assert figure["sha256"]


def test_the_figure_has_no_external_urls_and_uses_a_font_size_floor():
    rows = build("run-1", {"status": "failed"}, "output")
    svg = next(row["svg"] for row in rows if row["mime"] == "image/svg+xml")
    assert "http://" not in svg.replace("http://www.w3.org/2000/svg", "")
    assert "font-size=\"9\"" in svg or "font-size=\"10\"" in svg


def test_the_runs_surface_renders_artifacts_without_html_injection():
    surface = (ROOT / "gui/frontend/surfaces/surface-runs.js").read_text(encoding="utf-8")
    assert "renderRunArtifacts" in surface
    assert "data:image/svg+xml;base64" in surface
    assert "Save SVG" in surface
    assert "innerHTML" not in surface


def test_the_document_row_carries_the_final_text():
    rows = build("run-1", {"status": "completed"}, "# answer\n")
    document = next(row for row in rows if row["mime"] == "text/markdown")
    assert document["text"] == "# answer\n"
    assert document["bytes"] == len("# answer\n".encode("utf-8"))
