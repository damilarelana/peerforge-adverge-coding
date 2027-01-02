"""`modes` / `mode-pool`: the editor for a pool the resolver already understands.

The refusals matter more than the happy path: a pool the resolver would shrink at
dispatch must be refused at the edit, with the numbers named.
"""
from __future__ import annotations

import json

import pytest

from adverge import cli
from adverge.pool_cli import state


@pytest.fixture()
def cfg_file(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({
        "agents": [{"id": "a"}, {"id": "b"}, {"id": "c"}],
        "modes": {"swarm_convergence": {"min_agents": 2}, "swarm_solo": {}},
    }), encoding="utf-8")
    monkeypatch.setenv("ADVERGE_CONFIG", str(path))
    return path


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_t_pc_cli_01_an_undeclared_pool_lists_the_whole_roster(cfg_file):
    payload = state(_read(cfg_file))
    rows = {row["mode"]: row for row in payload["modes"]}
    assert rows["swarm_solo"]["pool"] == ["a", "b", "c"]
    assert rows["swarm_solo"]["declared"] is False
    assert rows["swarm_convergence"]["min_agents"] == 2


def test_t_pc_cli_02_a_pool_is_stored_in_roster_order(cfg_file, capsys):
    assert cli.main(["mode-pool", "swarm_convergence", "--agents", "c,a", "--min-agents", "2"]) == 0
    written = _read(cfg_file)["modes"]["swarm_convergence"]["pool"]
    assert written == ["a", "c"], "click order must not become run order"


def test_t_pc_cli_03_an_empty_selection_unsets_the_key(cfg_file):
    cli.main(["mode-pool", "swarm_convergence", "--agents", "a", "--min-agents", "1"])
    assert "pool" in _read(cfg_file)["modes"]["swarm_convergence"]
    assert cli.main(["mode-pool", "swarm_convergence", "--agents", ""]) == 0
    spec = _read(cfg_file)["modes"]["swarm_convergence"]
    assert "pool" not in spec, "empty means 'the roster', not a frozen copy of it"
    assert "min_agents" not in spec


def test_t_pc_cli_04_a_minimum_above_the_pool_is_refused(cfg_file, capsys):
    code = cli.main(["mode-pool", "swarm_convergence", "--agents", "a,b", "--min-agents", "3"])
    assert code == 2
    assert "min_agents 3 exceeds the 2" in capsys.readouterr().out
    assert _read(cfg_file)["modes"]["swarm_convergence"] == {"min_agents": 2}, "nothing written"


def test_t_pc_cli_05_an_unknown_agent_is_refused_with_the_roster(cfg_file, capsys):
    code = cli.main(["mode-pool", "swarm_solo", "--agents", "a,zzz"])
    assert code == 2
    out = capsys.readouterr().out
    assert "unknown agent(s): zzz" in out and "roster: a, b, c" in out


def test_t_pc_cli_06_listing_json_is_machine_readable(cfg_file, capsys):
    assert cli.main(["modes", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["roster"] == ["a", "b", "c"]
    assert [row["mode"] for row in payload["modes"]] == ["swarm_convergence", "swarm_solo"]
