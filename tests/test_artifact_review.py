"""Q14: the shared advisory artifact review is available as a CLI surface."""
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



import importlib.util
import sys
from pathlib import Path

ROOT = _repo_root()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adverge.decision_core.backends import FakeBackend


def _module():
    path = ROOT / "scripts" / "artifact_review.py"
    spec = importlib.util.spec_from_file_location("artifact_review_cli", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _answers():
    return [
        {"answer": "yes", "probs": {"yes": 0.9, "no": 0.1}, "confidence": 0.9},
        {"answer": "yes", "probs": {"yes": 0.8, "no": 0.2}, "confidence": 0.8},
        {"answer": "no", "probs": {"yes": 0.2, "no": 0.8}, "confidence": 0.8},
        {"answer": "accept", "probs": {"accept": 0.7, "regenerate": 0.2,
                                        "human_review": 0.1}, "confidence": 0.7},
    ]


def test_review_is_advisory_and_never_authorizes(tmp_path):
    image = tmp_path / "frame.png"
    image.write_bytes(b"not decoded by the fake backend")
    result = _module().review(image, backend=FakeBackend(_answers()))
    assert result["advisory"] is True and result["authorized_action"] is False
    assert result["ok"] is True
    assert len(result["review"]["results"]) == 4


def test_unavailable_and_non_image_are_typed_not_invented(tmp_path):
    module = _module()
    image = tmp_path / "frame.png"
    image.write_bytes(b"x")
    missing = module.review(image, backend=FakeBackend([], available=False))
    assert missing["unavailable"] is True
    assert missing["reason"] == "fake_unavailable"
    svg = tmp_path / "figure.svg"
    svg.write_text("<svg/>", encoding="utf-8")
    unsupported = module.review(svg, backend=FakeBackend(_answers()))
    assert unsupported["unavailable"] is True
    assert unsupported["reason"] == "unsupported_kind"
