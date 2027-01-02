"""Engine unit tests: state, ledger, convergence, config, canonicalisation."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from adverge import timeutil
from adverge.config_loader import ConfigError, deep_merge, load_global_config, validate_config
from adverge.convergence import check_convergence, run_tiebreaker
from adverge.core.canonicalize import canonicalize_draft
from adverge.isolation import enforce_workspace_permissions
from adverge.ledger import read_entries, verify_chain, write_ledger_entry
from adverge.obs.contracts import PreferencesUnreadable
from adverge.orchestrator.governor import Governor, GovernorError
from adverge.subsystems.complexity_router import score_task, suggest_mode
from adverge.subsystems.execugraph import ExecuGraph, GraphError
from adverge.subsystems.sanity_check import check as sanity_check

PASSING = {
    "pytest": 0, "coverage_line": 0.9, "coverage_branch": 0.8,
    "canary_all_failed": True, "mypy_exit": 0, "ruff_exit": 0,
    "cyclomatic_complexity": 3.0, "assertion_strength": 3.0,
    "dead_code_lines": 0, "proof_all_passed": True,
}


def test_timeutil_roundtrip():
    ts = timeutil.utc_now()
    assert timeutil.parse(timeutil.iso(ts)) == ts
    assert timeutil.iso(ts).endswith("Z")
    assert timeutil.age_days(timeutil.iso(ts)) == 0.0


def test_config_fails_closed_when_unreadable(tmp_path):
    with pytest.raises(PreferencesUnreadable) as excinfo:
        load_global_config(tmp_path / "missing.json")
    assert excinfo.value.status == "PREFERENCES_UNREADABLE"


def test_config_rejects_unknown_top_level_key():
    with pytest.raises(ConfigError) as excinfo:
        validate_config({"mode": "swarm_convergence", "invented_block": {}})
    assert excinfo.value.code == "UNKNOWN_EXTENSION_KEY"


def test_deep_merge_semantics():
    base = {"a": {"x": 1, "y": 2}, "b": [1, 2], "c": 3}
    override = {"a": {"y": 9, "z": 3}, "b": [7], "c": None}
    merged = deep_merge(base, override)
    assert merged == {"a": {"x": 1, "y": 9, "z": 3}, "b": [7]}
    assert base["c"] == 3  # inputs not mutated


def test_shipped_config_is_valid():
    config = load_global_config()
    validate_config(config)
    assert config["mode"] == "swarm_convergence"
    assert [agent["id"] for agent in config["agents"]] == [
        "opencode", "pi", "omp", "hermes", "dsh", "prime-agent", "ante"]
    assert {agent.get("api_backend", "") for agent in config["agents"]} == {""}
    assert {agent.get("api_base", "") for agent in config["agents"]} == {""}


def test_execugraph_terminal_is_immutable(tmp_path):
    graph = ExecuGraph("t", tmp_path)
    graph.add_node("START", "meta", [])
    graph.add_node("A", "phase", ["START"])
    graph.update_node("START", "completed")
    graph.update_node("A", "active")
    graph.update_node("A", "completed")
    with pytest.raises(GraphError):
        graph.update_node("A", "active")


def test_execugraph_edge_and_path(tmp_path):
    graph = ExecuGraph("t", tmp_path)
    graph.add_node("START", "meta", [])
    graph.add_node("A", "phase", ["START"])
    graph.add_node("FINAL_OUTPUT", "meta", ["A"])
    assert graph.get_path() == ["START", "A", "FINAL_OUTPUT"]
    graph.update_node("START", "completed")
    graph.update_node("A", "completed")
    graph.update_node("FINAL_OUTPUT", "completed")
    assert graph.validate() == []
    assert graph.as_dict()["metrics"]["total_nodes"] == 3


def test_execugraph_reloads_from_disk(tmp_path):
    graph = ExecuGraph("t", tmp_path)
    graph.add_node("START", "meta", [])
    graph.save()
    again = ExecuGraph("t", tmp_path)
    assert again.node("START")["status"] == "pending"


def test_ledger_chain_detects_tampering(tmp_path):
    write_ledger_entry("stage", "t1", {"round": 1}, root=tmp_path)
    write_ledger_entry("stage", "t1", {"round": 2}, root=tmp_path)
    assert verify_chain("stage", "t1", root=tmp_path)["ok"] is True
    path = tmp_path / "stages" / "t1.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    first["payload"]["round"] = 99
    lines[0] = json.dumps(first)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    result = verify_chain("stage", "t1", root=tmp_path)
    assert result["ok"] is False and result["broken_at"] == 0
    assert len(read_entries("stage", "t1", root=tmp_path)) == 2


def test_convergence_requires_all_gates_and_same_objections():
    assert check_convergence({"a": PASSING}, {"h"}, {"h"}, 2, {}) == (True, "a")
    assert check_convergence({"a": PASSING}, {"h"}, {"other"}, 2, {}) == (False, None)
    failing = dict(PASSING, pytest=1)
    assert check_convergence({"a": failing}, {"h"}, {"h"}, 2, {}) == (False, None)


def test_tiebreaker_weights_and_order():
    good = dict(PASSING, coverage_line=0.9, coverage_branch=0.8)
    better = dict(PASSING, coverage_line=1.0, coverage_branch=1.0)
    assert run_tiebreaker({"a": good, "b": better}, {}) == "b"
    with pytest.raises(ValueError):
        run_tiebreaker({}, {})


def test_canonicalize_extracts_python_fence(tmp_path):
    draft = tmp_path / "draft.md"
    draft.write_text("# Draft\n\n```python\ndef f() -> int:\n    return 1\n```\n",
                     encoding="utf-8")
    ok, text = canonicalize_draft(draft)
    assert ok and "def f" in text


def test_canonicalize_rejects_prose(tmp_path):
    draft = tmp_path / "draft.md"
    draft.write_text("This is only prose, no code at all.", encoding="utf-8")
    ok, reason = canonicalize_draft(draft)
    assert not ok and reason.startswith("ERR-CANON")


def test_isolation_rejects_escape(tmp_path):
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    enforce_workspace_permissions(allowed / "ws", 0o700, allowed_roots=[allowed])
    with pytest.raises(ValueError):
        enforce_workspace_permissions(tmp_path / "outside", 0o700, allowed_roots=[allowed])


def test_complexity_router_suggests_but_never_switches():
    bands = {"low": 3, "medium": 8, "high": 15}
    assert score_task("readme formatting", bands)[0] == "low"
    suggestion = suggest_mode("write a simple readme", {"complexity_router": {"enabled": True}})
    assert suggestion["suggested_mode"] in ("swarm_solo", "swarm_convergence", "swarm_sidekick")
    assert suggest_mode("x", {"complexity_router": {"enabled": False}}) == {"enabled": False}


def test_sanity_check_rejects_empty_and_repetition():
    assert sanity_check("")["ok"] is False
    assert sanity_check("same\n" * 20)["ok"] is False
    assert sanity_check("def f() -> int:\n    return 1\n")["ok"] is True


def test_governor_bounds_concurrency_and_budget():
    governor = Governor(max_concurrent=1, budget=0.5)
    with governor.slot():
        assert governor.active == 1
    assert governor.active == 0
    governor.charge(0.5)
    with pytest.raises(GovernorError):
        governor.charge(0.01)

def test_invariant_engine_reports_every_failure():
    from adverge.invariants.engine import Invariant, InvariantEngine

    engine = InvariantEngine([
        Invariant("A", "passes", lambda: (True, "ok")),
        Invariant("B", "fails", lambda: (False, "broken")),
    ])
    report = engine.run()
    assert report["ok"] is False
    assert [row["id"] for row in report["failed"]] == ["B"]
    with pytest.raises(ValueError):
        engine.register(Invariant("A", "duplicate", lambda: (True, "ok")))


def test_core_invariants_pass_on_this_build(tmp_path):
    from adverge.invariants.engine import InvariantEngine, core_invariants
    from adverge.routing import provider_store

    # Shipped agent routes are binding-neutral. Seed an operator binding in the
    # isolated test state so route validation passes on this build.
    provider_store.save_record({
        "id": "offline-test", "provider": "example",
        "display_name": "Offline Test", "base_url": "https://offline.test/v1",
        "api_protocol": "openai-chat", "api_key_env": "OFFLINE_TEST_KEY",
        "key_required": False, "models": [{"id": "offline-model"}],
        "model": "offline-model",
    })
    provider_store.save_mappings({
        harness: {"provider_id": "offline-test", "model_id": "offline-model",
                  "enabled": True}
        for harness in ("opencode", "pi", "omp", "hermes", "dsh",
                        "prime-agent", "ante")
    })
    report = InvariantEngine(core_invariants(tmp_path)).run()
    assert report["ok"] is True, report["failed"]


def test_membership_keeps_two_health_axes(tmp_path, monkeypatch):
    from adverge.membership import store as membership

    monkeypatch.setattr(membership, "WITHDRAWALS", tmp_path / "withdrawals.json")
    handle = membership.MembershipStore(tmp_path / "tasks")
    members = [membership.member("opencode", verified=True),
               membership.member("pi", verified=False, responded=True),
               membership.member("pi", responded=False)]
    handle.write("t1", members)
    payload = handle.read("t1")
    assert payload["summary"]["alive"] == 2
    assert payload["summary"]["passing"] == 1
    assert payload["summary"]["non_adversarial"] is True
    handle.withdraw("t1", "pi", "stalled")
    assert handle.withdrawn("pi") is True
    with pytest.raises(ValueError):
        handle.withdraw("t1", "pi", "")


def test_proof_adapter_fails_closed_when_prover_missing(tmp_path):
    from adverge.proof.proof_adapter import prove

    result = prove("theorem x : True", {"formal_proof": {"enabled": True,
                                                         "provers": ["definitely-not-a-prover"],
                                                         "ensemble_rule": "all"}},
                   workdir=tmp_path)
    assert result["all_passed"] is False
    assert result["provers"][0]["present"] is False
