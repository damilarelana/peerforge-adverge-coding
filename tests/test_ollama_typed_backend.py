"""Q17: typed decisions through the shared Ollama engine, no new engine."""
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

from adverge.decision_core.backends import OllamaTypedBackend
from adverge.decision_core.contract import Question


class FakeTransport:
    def __init__(self, tags=None, body=None):
        self.tags = tags or {"models": [{"name": "qwen3-vl:2b-instruct"}]}
        self.body = body or {"logprobs": [{"token": "A", "logprob": -0.1,
                                            "top_logprobs": [
                                                {"token": "A", "logprob": -0.1},
                                                {"token": "B", "logprob": -1.2}]}]}
        self.calls = []

    def get_json(self, url, timeout):
        self.calls.append(("GET", url))
        return self.tags

    def post_json(self, url, payload, timeout):
        self.calls.append(("POST", url, payload))
        return self.body


def test_available_only_when_model_is_pulled():
    assert OllamaTypedBackend(transport=FakeTransport()).available()["ok"] is True
    missing = FakeTransport(tags={"models": [{"name": "other:latest"}]})
    assert OllamaTypedBackend(transport=missing).available()["reason"] == "model_not_pulled"


def test_logprobs_map_to_choice_and_no_second_engine_is_used():
    transport = FakeTransport()
    backend = OllamaTypedBackend(transport=transport)
    rows = backend.ask("plain text", [Question("choice", "Next?",
                                               ("accept", "regenerate"))])
    assert rows[0].answer == "accept"
    assert rows[0].confidence > 0.5
    assert transport.calls[0][0] == "GET"
    assert transport.calls[1][1].endswith("/api/generate")


def test_yesno_uses_yes_no_tokens():
    body = {"logprobs": [{"token": "yes", "logprob": -0.02,
                          "top_logprobs": [{"token": "yes", "logprob": -0.02},
                                           {"token": "no", "logprob": -3.9}]}]}
    rows = OllamaTypedBackend(transport=FakeTransport(body=body)).ask(
        "text", [Question("yesno", "Is it present?")])
    assert rows[0].answer == "yes" and rows[0].confidence > 0.9


def test_missing_logprobs_is_typed_failure():
    try:
        OllamaTypedBackend(transport=FakeTransport(body={"logprobs": []})).ask(
            "text", [Question("yesno", "Q?")])
        assert False, "expected ValueError"
    except ValueError as exc:
        assert "no_logprobs" in str(exc)
