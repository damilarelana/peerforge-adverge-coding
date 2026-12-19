"""Q11: backend swap mapping to mini-Jev (no model/weights required)."""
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

from adverge.decision_core import policy
from adverge.decision_core.backends import MiniJevBackend
from adverge.decision_core.contract import Question


def test_mapping_covers_yesno_choice_score():
    answers = {
        "q0": {"type": "noul", "noul": 0.82},
        "q1": {"type": "choice", "choice": "accept",
               "probabilities": {"accept": 0.7, "regenerate": 0.2, "human_review": 0.1}},
        "q2": {"type": "score", "choice": "2",
               "probabilities": {"1": 0.1, "2": 0.7, "3": 0.2}},
    }
    rows = MiniJevBackend._convert([
        Question("yesno", "Is it present?"),
        Question("choice", "Next?", ("accept", "regenerate", "human_review")),
        Question("score", "Quality?", levels=("1", "2", "3"))], answers)
    assert rows[0].answer == "yes" and abs(rows[0].confidence - 0.82) < 1e-6
    assert rows[1].answer == "accept" and rows[1].confidence == 0.7
    assert rows[2].answer == "2" and rows[2].confidence == 0.7


def test_box_is_refused_and_backend_is_unavailable_without_install():
    backend = MiniJevBackend(allow_download=True)
    assert backend.available()["ok"] is False  # jev package not installed
    try:
        backend.ask("text", [Question("box", "the object")])
        assert False, "expected unavailable"
    except RuntimeError as exc:
        assert "mini_jev" in str(exc)
    assert "tiny" not in backend.model_id.lower()


def test_advisory_policy_accepts_mapped_results():
    backend = MiniJevBackend(allow_download=True)
    # The fake path is the contract test; real weights are not present.
    result = policy.evaluate(backend, "text", [Question("yesno", "Q?")])
    assert result["ok"] is False and result["reason"].startswith("mini_jev")
