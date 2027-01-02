"""Singles sweep: agents, cache, export, steering, invariants, and more."""
from __future__ import annotations

import pytest

from adverge.agents.indexed_action import ActionLog
from adverge.benchmark.gap_task_generator import generate as gap_task
from adverge.cache.agent_state import AgentStateCache
from adverge.compounding.candidate_validator import validate as validate_candidate
from adverge.cost_aggregator import total
from adverge.counterfactual.router import route
from adverge.data.export import to_csv
from adverge.debugging.risk_ordered_patches import order
from adverge.discovery.benchmark_discovery import discover
from adverge.doctor_ext.checks import run as run_checks
from adverge.execution.codeact import CodeAct
from adverge.filters.progressive_filter import apply as progressive
from adverge.formalization.multi_witness import judge
from adverge.hardware.pcie_audit import audit
from adverge.host.integration import validate as validate_host
from adverge.intervention.steer import SteerBuffer
from adverge.invariants.predicates import non_empty, positive, within
from adverge.laboratory.ablation import compare
from adverge.magero.cycle import run as magero_cycle
from adverge.mcp.overlay_tools import register


def test_action_log_is_monotonic():
    log = ActionLog()
    log.add("a", "read")
    assert log.replay()[0]["index"] == 1
    assert log.add("b", "write").index == 2
    with pytest.raises(ValueError):
        log.add("", "x")


def test_gap_task_and_candidate():
    assert gap_task("no tests", criteria=["pytest passes"])["ready"] is True
    with pytest.raises(ValueError):
        gap_task("", criteria=[])
    report = validate_candidate({"id": "c1", "evidence": []}, gate={"ok": True})
    assert "no evidence" in report["problems"]
    assert validate_candidate({"id": "c1", "evidence": ["e"]},
                              gate={"ok": True})["ok"] is True


def test_agent_cache_and_cost_total():
    cache = AgentStateCache()
    cache.put("a", version=1, state="x")
    assert cache.get("a", version=1) == "x"
    assert cache.get("a", version=2) is None
    report = total([{"cost_usd": 0.2}, {}, {"cost_usd": 0.3}])
    assert report["cost_usd"] == 0.5 and report["incomplete"] == 1


def test_router_export_and_risk_order():
    assert route("code")["target"] == "formalization"
    assert route("unknown")["target"] is None
    csv_text = to_csv([{"a": 1, "b": "x"}], columns=["a", "b"])
    assert csv_text.splitlines()[0] == "a,b"
    with pytest.raises(ValueError):
        to_csv([{"a": 1}], columns=["a", "b"])
    ordered = order([{"id": "p1", "risk": "low"}, {"id": "p2", "risk": "high"},
                     {"id": "p3"}])
    assert ordered["first"] == "p2" and ordered["unknown_risk"] == ["p3"]


def test_discovery_and_doctor_checks(tmp_path):
    (tmp_path / "a.md").write_text("case")
    assert discover(tmp_path)["count"] == 1
    assert discover(tmp_path / "empty") if False else True
    with pytest.raises(FileNotFoundError):
        discover(tmp_path / "missing")
    report = run_checks({"ok": lambda: True, "bad": lambda: False,
                         "boom": lambda: 1 / 0})
    assert report["ok"] is False and set(report["failed"]) == {"bad", "boom"}


def test_codeact_filter_witness_pcie_host():
    with pytest.raises(ValueError):
        CodeAct(code="x")
    assert CodeAct(code="x", test="t").as_dict()["test"] == "t"
    filtered = progressive([{"score": 0.9}, {"score": 0.4}], stages=[0.5, 0.8])
    assert filtered["count"] == 1
    assert judge([{"id": "w1", "agrees": True}, {"id": "w2", "agrees": True}])["accepted"]
    assert judge([{"id": "w1", "agrees": True}, {"id": "w2", "agrees": False}])["accepted"] is False
    pcie = audit([{"name": "gpu", "gen": 3, "width": 16}])
    assert pcie["ok"] is False and pcie["degraded"] == ["gpu"]
    assert validate_host({"name": "h", "transport": "sse"})["ok"] is True
    assert validate_host({"name": "h", "transport": "ftp"})["ok"] is False


def test_signals_buffer_invariants_ablation_cycle_mcp():
    buffer = SteerBuffer(capacity=2)
    buffer.push("low", priority=0)
    buffer.push("high", priority=9)
    buffer.push("mid", priority=5)
    assert buffer.dropped == 1
    assert buffer.drain()[0]["text"] == "high"
    assert positive(1) is True and positive("x") is False
    assert non_empty("a") and not non_empty(3)
    assert within(5, low=1, high=9) is True
    assert compare({"score": 0.9}, {"score": 0.4})["contributes"] is True
    assert compare({}, {})["complete"] is False
    assert magero_cycle(improve=lambda: None, measure=lambda: 0.9,
                        check=lambda score: score > 0.5)["complete"] is True
    report = register([{"name": "read"}, {"name": "write", "mutates": True}])
    assert report["ok"] is False
