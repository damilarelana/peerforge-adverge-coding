"""Security, decision, reroute, context, and grader contracts (Parts 206–337)."""
from __future__ import annotations

import pytest

from adverge.context.virtualized import Block, ContextPacker
from adverge.decisions.calibrated import Calibrator
from adverge.decisions.honesty import (SyntheticValueError, is_synthetic,
                                       require_measured, tag)
from adverge.decisions.primitives import DecisionKind, Verdict, classify
from adverge.decisions.two_layer_gate import TwoLayerGate, deny_rule
from adverge.quality.spec_fidelity_check import check as fidelity_check
from adverge.reroute.engine import RerouteEngine
from adverge.reroute.log import RerouteLog
from adverge.reroute.policies import Policy, PolicySet
from adverge.reroute.replay import replay
from adverge.reroute.signals import from_metric, severity_for, worst
from adverge.security.agent_iam import AgentIAM, IAMError
from adverge.security.authorization import PolicyEngine, Rule
from adverge.security.canonical import canonical_json, constant_time_equal, sha256_hex
from adverge.security.evidence_chain import EvidenceChain
from adverge.security.host_enforcement import (ContainmentError, check_binary,
                                               resolve_within, scrub_environment)
from adverge.security.router import ActionRouter, RoutingError
from adverge.storage.delta_draft import DeltaError, apply_delta, make_delta
from adverge.verification.dynamic_grader import select
from adverge.verification.reference import Case, grade
from adverge.verification.test_grader import grade_metrics


# --------------------------------------------------------------------- security
def test_canonical_json_is_stable():
    left = canonical_json({"b": 1, "a": [2, 3]})
    right = canonical_json({"a": [2, 3], "b": 1})
    assert left == right == '{"a":[2,3],"b":1}'
    assert sha256_hex(left) == sha256_hex(right)
    assert constant_time_equal("token", "token")
    assert not constant_time_equal("token", "tokeN")


def test_iam_binds_scope_task_and_expiry():
    iam = AgentIAM(b"secret", clock=lambda: 1000)
    token = iam.issue("opencode", ["run", "read"], task_id="t1", ttl_seconds=60)
    claims = iam.verify(token, scope="run", task_id="t1")
    assert claims.agent_id == "opencode"
    with pytest.raises(IAMError):
        iam.verify(token, scope="admin")
    with pytest.raises(IAMError):
        iam.verify(token, task_id="t2")
    with pytest.raises(IAMError):
        AgentIAM(b"secret", clock=lambda: 2000).verify(token)
    with pytest.raises(IAMError):
        iam.verify(token[:-2] + "00")


def test_policy_default_deny_and_scope():
    engine = PolicyEngine([Rule("run.*", "task/*", "run")])
    assert engine.evaluate(action="run.start", resource="task/1",
                           scopes=["run"]).allowed
    assert not engine.evaluate(action="run.start", resource="task/1").allowed
    assert not engine.evaluate(action="ledger.read", resource="ledger/x",
                               scopes=["run"]).allowed
    deny = PolicyEngine([Rule("db.*", "*", allow=False),
                         Rule("*", "*", allow=True)])
    assert not deny.evaluate(action="db.drop", resource="x").allowed


def test_router_refuses_unknown_and_unauthorized():
    policy = PolicyEngine([Rule("math.add", "*", "run")])
    router = ActionRouter(policy)
    router.register("math.add", lambda a, b: a + b, required_scope="run")
    assert router.dispatch("math.add", scopes=["run"], a=2, b=3) == 5
    with pytest.raises(RoutingError):
        router.dispatch("math.add", scopes=[], a=2, b=3)
    with pytest.raises(RoutingError):
        router.dispatch("math.divide", scopes=["run"], a=1, b=2)


def test_evidence_chain_detects_edit(tmp_path):
    chain = EvidenceChain(tmp_path / "evidence.jsonl")
    chain.append("claim", {"id": "c1"})
    chain.append("claim", {"id": "c2"})
    assert chain.verify()["ok"] is True
    lines = (tmp_path / "evidence.jsonl").read_text().splitlines()
    lines[0] = lines[0].replace("c1", "c9")
    (tmp_path / "evidence.jsonl").write_text("\n".join(lines) + "\n")
    assert chain.verify()["ok"] is False


def test_host_enforcement_contains_paths_and_env(monkeypatch):
    import tempfile
    from pathlib import Path
    # Pin the resolution: this asserts the containment rule for a binary in an
    # allowed directory, not which python3 the ambient PATH happens to expose
    # (a toolchain shim outside /usr/bin must be refused, and is not the subject).
    monkeypatch.setattr("adverge.security.host_enforcement.shutil.which",
                        lambda name: "/usr/bin/python3" if name == "python3" else None)
    with tempfile.TemporaryDirectory() as root:
        inside = Path(root) / "a" / "b.txt"
        assert resolve_within(inside, [root]) == inside.resolve()
        with pytest.raises(ContainmentError):
            resolve_within(Path(root).parent / "outside", [root])
    env = scrub_environment({"PATH": "/bin", "SECRET": "x"}, allow=("PATH",))
    assert env == {"PATH": "/bin"}
    assert check_binary("python3")
    with pytest.raises(ContainmentError):
        from adverge.security.host_enforcement import assert_no_shell_metacharacters
        assert_no_shell_metacharacters("ok; rm -rf /")


# -------------------------------------------------------------------- decisions
def test_classify_bands_and_abstention():
    assert classify(0.95).kind is DecisionKind.ALLOW
    assert classify(0.5).kind is DecisionKind.ABSTAIN
    assert classify(0.1).kind is DecisionKind.DENY
    with pytest.raises(ValueError):
        Verdict(DecisionKind.ALLOW, 0.5, "x", "IMAGINED")


def test_two_layer_gate_hard_deny_beats_scorer():
    gate = TwoLayerGate(
        hard_rules=(deny_rule("budget", lambda f: f.get("over_budget", False),
                              "budget exceeded"),),
        scorer=lambda features: 0.99)
    assert gate.decide({"over_budget": True}).kind is DecisionKind.DENY
    assert gate.decide({"over_budget": False}).kind is DecisionKind.ALLOW
    broken = TwoLayerGate(scorer=lambda features: 1 / 0)
    assert broken.decide({}).kind is DecisionKind.ABSTAIN


def test_honesty_refuses_synthetic_at_writer():
    assert require_measured(tag(3, "measured"))["value"] == 3
    assert is_synthetic(tag(3, "synthetic"))
    with pytest.raises(SyntheticValueError):
        require_measured(tag(3, "synthetic"))


def test_calibrator_shrinks_sparse_bins():
    calibrator = Calibrator(bins=5).fit([(0.1, 0), (0.1, 0), (0.9, 1), (0.9, 1)])
    assert 0.0 < calibrator.predict(0.9) < 1.0
    assert 0.0 < calibrator.predict(0.1) < 1.0
    assert calibrator.predict(0.55) == pytest.approx(calibrator.base_rate, abs=0.1)
    assert calibrator.expected_calibration_error([(0.9, 1), (0.1, 0)]) >= 0.0


# ---------------------------------------------------------------------- reroute
def _policy(**overrides):
    payload = dict(name="latency", metric="p95_ms", threshold=100.0,
                   action="escalate", cooldown_seconds=60, hysteresis=10.0)
    payload.update(overrides)
    return Policy(**payload)


def test_signal_severity_and_worst():
    row = from_metric("p95_ms", 150.0, warning=100.0, critical=140.0)
    assert row["severity"] == "critical"
    assert severity_for(50.0, warning=100.0, critical=140.0) == "info"
    assert worst([{"severity": "info"}, {"severity": "critical"}]) == "critical"


def test_reroute_cooldown_and_release(tmp_path):
    log = RerouteLog(tmp_path / "reroute.jsonl")
    engine = RerouteEngine(PolicySet([_policy()]), log=log, clock=lambda: 0)
    actions = engine.observe({"p95_ms": 120.0}, now=0)
    assert [action.action for action in actions] == ["escalate"]
    assert engine.observe({"p95_ms": 120.0}, now=10) == []  # inside cooldown
    engine.observe({"p95_ms": 10.0}, now=20)  # release below threshold-hysteresis
    assert engine.observe({"p95_ms": 200.0}, now=100)
    entries = log.entries()
    assert replay(entries)["actions"] == 2


def test_policy_rejects_unknown_action():
    with pytest.raises(ValueError):
        Policy(name="x", metric="m", threshold=1.0, action="explode")


# ---------------------------------------------------------------- graders/context
def test_reference_grader_reports_mismatch():
    report = grade([Case("a", 1.0, 1.05, tolerance=0.1),
                    Case("b", "x", "y")])
    assert report["passed"] == 1 and len(report["failed"]) == 1
    assert report["ok"] is False
    assert grade([])["ok"] is False


def test_test_grader_abstains_without_evidence():
    assert grade_metrics({}).kind is DecisionKind.ABSTAIN
    passing = {"pytest": 0, "coverage_line": 0.9, "coverage_branch": 0.8,
               "canary_all_failed": True, "mypy_exit": 0, "ruff_exit": 0}
    assert grade_metrics(passing).kind is DecisionKind.ALLOW
    assert grade_metrics(dict(passing, pytest=1)).kind is DecisionKind.DENY


def test_dynamic_grader_selects_by_suffix():
    assert select("draft.py")["grader"] == "test_suite"
    assert select("data.json")["grader"] == "reference"
    assert select("image.png")["grader"] == "abstain"


def test_context_packer_budget_and_provenance():
    packer = ContextPacker(budget_tokens=30)
    packed = packer.pack([
        Block("rules.md", "a" * 80, relevance=0.9),
        Block("notes.md", "b" * 80, relevance=0.1),
    ])
    assert packed.included == ["rules.md"]
    assert packed.dropped == ["notes.md"]
    assert "rules.md" in packed.text


def test_delta_roundtrip_and_base_mismatch():
    base = "one\ntwo\n"
    revision = "one\nTWO\nthree\n"
    delta = make_delta(base, revision)
    assert apply_delta(base, delta) == revision
    with pytest.raises(DeltaError):
        apply_delta("different\n", delta)


def test_spec_fidelity_rejects_unknown_ids():
    spec = "# PART 1\n# PART 2\nINV-1 here\n"
    assert fidelity_check("see Part 2 and INV-1", spec)["ok"] is True
    report = fidelity_check("see Part 999 and INV-9999", spec)
    assert report["ok"] is False
    assert report["unknown_parts"] == ["999"]