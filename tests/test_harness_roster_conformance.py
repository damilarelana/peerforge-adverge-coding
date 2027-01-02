"""The shipped harness roster is exactly the six (W2 conformance)."""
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
from pathlib import Path

import yaml

from adverge.harnesses.roster import ACTIVE_HARNESSES

ROOT = _repo_root()


def _yaml_agents():
    payload = yaml.safe_load((ROOT / "adverge" / "agents.yaml").read_text(encoding="utf-8")) or {}
    return [row for row in payload.get("agents") or [] if isinstance(row, dict)]


def _config_agents():
    payload = json.loads((ROOT / "adverge" / "config.json").read_text(encoding="utf-8"))
    return [row for row in payload.get("agents") or [] if isinstance(row, dict)]


def test_the_active_roster_is_exactly_seven():
    assert len(ACTIVE_HARNESSES) == 7
    assert set(ACTIVE_HARNESSES) == {"opencode", "pi", "hermes", "omp", "dsh",
                                     "prime-agent", "ante"}


def test_the_shipped_agents_yaml_is_the_active_roster():
    rows = _yaml_agents()

    assert len(rows) == len(ACTIVE_HARNESSES)
    assert {row.get("id") for row in rows} == set(ACTIVE_HARNESSES)
    for row in rows:
        assert row.get("id") == row.get("harness"), row


def test_the_shipped_config_agents_are_the_active_roster():
    rows = _config_agents()

    assert {row.get("id") for row in rows} == set(ACTIVE_HARNESSES)
