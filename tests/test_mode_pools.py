"""Per-mode agent pools (peerforge-adverge-coding)."""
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

import pytest

from adverge.modes import pool
from adverge.modes._common import select_agents

ENGINE = _repo_root() / "adverge" / "config.json"


@pytest.fixture()
def engine(tmp_path):
    target = tmp_path / "config.json"
    target.write_text(ENGINE.read_text(encoding="utf-8"), encoding="utf-8")
    return target


def test_t_mp_01_no_pool_means_the_whole_roster():
    cfg = {"agents": [{"id": "a"}, {"id": "b"}], "modes": {"swarm_convergence": {}}}
    assert [r["id"] for r in pool.mode_pool(cfg, "swarm_convergence")] == ["a", "b"]


def test_t_mp_02_a_pool_filters_in_roster_order():
    cfg = {"agents": [{"id": "a"}, {"id": "b"}, {"id": "c"}],
           "modes": {"swarm_convergence": {"pool": ["c", "a"]}}}
    assert [r["id"] for r in pool.mode_pool(cfg, "swarm_convergence")] == ["a", "c"]


def test_t_mp_03_selection_is_honoured_inside_the_pool():
    cfg = {"agents": [{"id": "a"}, {"id": "b"}, {"id": "c"}, {"id": "d"}],
           "modes": {"swarm_convergence": {"pool": ["a", "c"], "min_agents": 2, "max_agents": 2}}}
    assert select_agents(cfg, {"agents": ["c"]}, mode="swarm_convergence") == ["a", "c"], (
        "a request below the floor falls back to the pool, never outside it")
    assert select_agents(cfg, {"agents": ["a"]}, mode="swarm_convergence") == ["a", "c"], (
        "one agent is below the floor of two, so the pool fills the quorum")
    assert select_agents(cfg, {}, mode="swarm_reviewer") == ["a", "b", "c", "d"]


def test_t_mp_04_mode_numbers_win_over_the_defaults():
    cfg = {"agents": [{"id": "a"}, {"id": "b"}, {"id": "c"}],
           "modes": {"swarm_convergence": {"min_agents": 3, "max_agents": 3}}}
    assert select_agents(cfg, {}, mode="swarm_convergence") == ["a", "b", "c"]


def test_t_mp_05_set_writes_and_clears(engine):
    ids = [row["id"] for row in json.loads(engine.read_text(encoding="utf-8"))["agents"]][:3]
    assert pool.set_mode_pool("swarm_convergence", ids, 2, engine)["pool"] == ids
    assert pool.set_mode_pool("swarm_convergence", [], None, engine)["pool"] == []


def test_t_mp_06_refusals_leave_the_file_untouched(engine):
    before = engine.read_text(encoding="utf-8")
    single = [row["id"] for row in json.loads(before)["agents"]][0]
    for call in (lambda: pool.set_mode_pool("nope", [], None, engine),
                 lambda: pool.set_mode_pool("swarm_convergence", ["ghost"], None, engine),
                 lambda: pool.set_mode_pool("swarm_convergence", [single], 2, engine)):
        with pytest.raises(ValueError):
            call()
    assert engine.read_text(encoding="utf-8") == before
