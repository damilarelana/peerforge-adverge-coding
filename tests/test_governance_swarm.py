"""Governance records, surface lock, waste, and swarm analysis."""
from __future__ import annotations

import pytest

from adverge.governance.approval_manager import Approval, ApprovalManager
from adverge.governance.checkpoint_ledger import CheckpointLedger
from adverge.governance.discovery_log import DiscoveryLog
from adverge.governance.freeze_attest import attest
from adverge.governance.surface_lock import check as surface_check
from adverge.governance.waste_tolerance import assess
from adverge.swarm.convergence_report import report as convergence
from adverge.swarm.graph import SwarmGraph
from adverge.swarm.overlap_detector import detect as overlap
from adverge.swarm.structural_convergence import report as structural
from adverge.swarm.swarm_graph import analyse
from adverge.swarm.tree_generator import build as build_tree


def test_approvals_fail_closed_and_expire():
    manager = ApprovalManager()
    assert manager.decide("deploy", now="2026-01-01")["allowed"] is False
    manager.record(Approval("a1", "deploy", "alice", "release",
                            expires_at="2026-02-01"))
    assert manager.decide("deploy", now="2026-01-15")["allowed"] is True
    assert manager.decide("deploy", now="2026-03-01")["reason"] == "approval expired"
    with pytest.raises(ValueError):
        Approval("a2", "deploy", "", "x")


def test_checkpoint_ledger_refuses_duplicates():
    ledger = CheckpointLedger()
    ledger.append("c1", ts="t", digest="d")
    assert ledger.latest()["id"] == "c1"
    with pytest.raises(ValueError):
        ledger.append("c1", ts="t2", digest="d2")
    assert ledger.count() == 1


def test_discovery_log_requires_evidence(tmp_path):
    log = DiscoveryLog(tmp_path / "d.jsonl")
    log.record("found", actor="alice", evidence="run 4")
    assert log.rows()[0]["event"] == "found"
    with pytest.raises(ValueError):
        log.record("found", actor="alice", evidence="  ")


def test_freeze_attestation(tmp_path):
    target = tmp_path / "f.txt"
    target.write_text("x")
    from adverge.security.canonical import sha256_hex
    good = attest(tmp_path, {"f.txt": sha256_hex(b"x")})
    assert good["ok"] is True
    assert attest(tmp_path, {"f.txt": "0" * 64})["problems"][0]["problem"] == "hash changed"
    assert attest(tmp_path, {"missing": "x"})["ok"] is False


def test_surface_lock_flags_undeclared_surfaces():
    report = surface_check(["overview", "rail"], declared=["overview", "work"])
    assert report["ok"] is False and report["extra"] == ["rail"]
    assert surface_check(["overview"], declared=["overview"])["ok"] is True


def test_waste_tolerance_stops_past_the_line():
    assert assess(20, 100)["verdict"] == "continue"
    assert assess(40, 100)["verdict"] == "stop"
    with pytest.raises(ValueError):
        assess(200, 100)


def test_swarm_graph_and_analysis():
    graph = SwarmGraph()
    graph.add("a")
    graph.add("b")
    assert graph.edge("a", "b")["ok"] is True
    assert graph.edge("a", "ghost")["ok"] is False
    with pytest.raises(ValueError):
        graph.add("a")
    report = analyse(["a", "b", "c"], [{"from": "a", "to": "b"}])
    assert report["isolated"] == ["c"]
    assert report["fan_out"]["a"] == 1


def test_tree_generation_is_deterministic():
    first = build_tree("root", ["b", "a", "c"], fan_out=2)
    second = build_tree("root", ["c", "a", "b"], fan_out=2)
    assert first["tree"] == second["tree"]
    assert first["complete"] is True and first["assigned"] == 3
    with pytest.raises(ValueError):
        build_tree("", ["a"])


def test_convergence_reports_and_overlap():
    report = convergence({"a": "x", "b": "x", "c": "y"})
    assert report["majority"] == "x" and report["share"] == 0.6667
    assert report["converged"] is False
    assert convergence({"a": "x", "b": "x"})["converged"] is True
    assert convergence({})["converged"] is False
    overlapped = overlap({"a": "parser reads tokens", "b": "parser reads tokens"})
    assert overlapped["overlap"] is True
    structural_report = structural({"a": "# H\n- b\n", "b": "# H\n- c\n"})
    assert structural_report["converged"] is True
