"""Q20: one-card serialization and queue telemetry without a new engine."""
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

from adverge.decision_core.backends import FakeBackend
from adverge.decision_core.broker import InferenceBroker
from adverge.decision_core.contract import Question


def test_broker_runs_and_reports_queue_telemetry(tmp_path):
    broker = InferenceBroker(lock_path=tmp_path / "lock")
    backend = FakeBackend([{"answer": "yes", "confidence": 0.9}])
    result = broker.run(backend, "state", [Question("yesno", "Q?")])
    assert result["ok"] is True
    assert result["broker"] == "shared_file_lock"
    assert result["queue_wait_seconds"] >= 0
    assert result["total_seconds"] >= result["queue_wait_seconds"]


def test_an_already_held_lock_is_a_typed_timeout(tmp_path):
    broker = InferenceBroker(lock_path=tmp_path / "lock", timeout=0.05)
    backend = FakeBackend([{"answer": "yes", "confidence": 0.9}])
    with broker.lease(timeout=1):
        result = broker.run(backend, "state", [Question("yesno", "Q?")],
                            timeout=0.05)
    assert result["ok"] is False
    assert result["reason"] == "inference_broker_lock_timeout"


def test_broker_does_not_add_authority(tmp_path):
    broker = InferenceBroker(lock_path=tmp_path / "lock")
    backend = FakeBackend([{"answer": "accept", "confidence": 0.99}])
    result = broker.run(backend, "state", [Question("yesno", "Q?")])
    assert all(row["advisory"] and not row["authorized_action"]
               for row in result["results"])
