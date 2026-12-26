"""Q7/Q16/Q22: an SVG artifact can be reviewed and acknowledged, advisory only."""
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
import sys
from pathlib import Path

ROOT = _repo_root()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adverge.decision_core import advisory  # noqa: E402
from adverge.decision_core.backends import FakeBackend  # noqa: E402
from adverge import svg_raster  # noqa: E402


def _answers():
    return [
        {"answer": "yes", "probs": {"yes": 0.9, "no": 0.1}, "confidence": 0.9},
        {"answer": "yes", "probs": {"yes": 0.8, "no": 0.2}, "confidence": 0.8},
        {"answer": "no", "probs": {"yes": 0.2, "no": 0.8}, "confidence": 0.8},
        {"answer": "accept", "probs": {"accept": 0.7, "regenerate": 0.2,
                                        "human_review": 0.1}, "confidence": 0.7},
    ]


def test_svg_review_is_advisory_and_never_authorizes(monkeypatch):
    monkeypatch.setattr(svg_raster, "render_svg",
                        lambda _svg, **_kw: {"ok": True, "png": b"\x89PNG\r\n"})
    result = advisory.review_svg("<svg/>", backend=FakeBackend(_answers()))
    assert result["ok"] is True
    assert result["advisory"] is True and result["authorized_action"] is False
    assert len(result["review"]["results"]) == 4


def test_a_missing_renderer_is_typed_unavailable(monkeypatch):
    monkeypatch.setattr(svg_raster, "render_svg",
                        lambda _svg, **_kw: {"ok": False,
                                             "unavailable": True,
                                             "reason": "playwright_missing"})
    result = advisory.review_svg("<svg/>", backend=FakeBackend(_answers()))
    assert result["unavailable"] is True
    assert result["reason"] == "playwright_missing"
    assert result["authorized_action"] is False


def test_decisions_append_and_unknown_decisions_are_refused(tmp_path):
    path = tmp_path / "advisory_reviews.jsonl"
    first = advisory.record_decision(path, artifact_id="figure",
                                     decision="acknowledge", run_id="run-1")
    second = advisory.record_decision(path, artifact_id="figure",
                                      decision="dismiss", run_id="run-1")
    refused = advisory.record_decision(path, artifact_id="figure",
                                       decision="accept")
    assert first["ok"] and second["ok"]
    assert refused["ok"] is False and refused["reason"] == "unknown_decision"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert [row["decision"] for row in rows] == ["acknowledge", "dismiss"]
    assert all(row["advisory"] is True for row in rows)
    assert all(row["authorized_action"] is False for row in rows)


def test_a_simple_svg_renders_to_png_or_is_typed_unavailable():
    result = svg_raster.render_svg(
        '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="30">'
        '<rect width="40" height="30" fill="red"/></svg>')
    if not result.get("ok"):
        assert result.get("unavailable") is True
        return
    assert result["png"].startswith(b"\x89PNG")
    assert result["width"] == 768 and result["height"] == 432


def test_the_safety_checks_run_before_any_browser():
    assert svg_raster.render_svg("<svg><script>alert(1)</script></svg>")["reason"] == "unsafe_svg"
    assert svg_raster.render_svg(
        '<svg><image href="https://example.com/x.png"/></svg>'
    )["reason"] == "external_reference"
    assert svg_raster.render_svg("")["reason"] == "empty_svg"
