"""TIRX adapters, routing, exposure, cost, patterns, security, verification."""
from __future__ import annotations

import sys

import pytest

from adverge.tirx.adapter import call
from adverge.tirx.concurrent import run as run_concurrent
from adverge.tirx.cost_bridge import CostBridge
from adverge.tirx.pattern_bridge import patterns
from adverge.tirx.reconciler import reconcile
from adverge.tirx.router import ToolRouter
from adverge.tirx.security_bridge import check as security_check
from adverge.tirx.tool_exposure import exposed
from adverge.tirx.util import args_key, digest, preview
from adverge.tirx.verify_bridge import verify


def test_adapter_returns_errors_not_raises():
    ok = call("echo", lambda value: value, value=3)
    assert ok.ok is True and ok.value == 3
    broken = call("boom", lambda: 1 / 0)
    assert broken.ok is False and "ZeroDivision" in broken.error
    with pytest.raises(ValueError):
        call("", lambda: None)


def test_router_refuses_unknown_tools():
    router = ToolRouter()
    router.register("add", lambda a, b: a + b)
    assert router.dispatch("add", a=1, b=2)["value"] == 3
    missing = router.dispatch("ghost")
    assert missing["ok"] is False and missing["available"] == ["add"]
    with pytest.raises(ValueError):
        router.register("add", lambda: None)


def test_exposure_respects_allowlist():
    tools = [{"name": "read", "scope": "fs"}, {"name": "deploy", "scope": "ops"}]
    assert [row["name"] for row in exposed(tools, allow_scopes=["fs"])["visible"]] == ["read"]
    empty = exposed(tools, allow_scopes=[])
    assert empty["empty_policy"] is True and empty["count"] == 0


def test_cost_bridge_refuses_overspend():
    bridge = CostBridge(cap_usd=1.0)
    assert bridge.reserve("read", 0.6)["ok"] is True
    refused = bridge.reserve("deploy", 0.6)
    assert refused["ok"] is False and refused["remaining"] == 0.4
    with pytest.raises(ValueError):
        CostBridge(cap_usd=0)


def test_patterns_and_reconciliation():
    calls = [{"tool": "read", "args": {"p": "a"}}] * 2 + [{"tool": "write"}]
    report = patterns(calls)
    assert report["repeated"] == 1 and report["distinct"] == 2
    assert reconcile(1, 1)["state"] == "agree"
    assert reconcile(1, 2)["state"] == "conflict"
    assert reconcile(None, 2)["state"] == "incomplete"
    assert digest({"a": 1}) == digest({"a": 1})
    assert preview("x" * 50, limit=10).endswith("(50 chars)")


def test_concurrent_calls_keep_order():
    report = run_concurrent([lambda: 1, lambda: 2, lambda: 3], workers=2)
    assert [row["value"] for row in report["results"]] == [1, 2, 3]
    assert report["ok"] is True


def test_security_bridge_blocks_secrets_and_escapes(tmp_path):
    inside = security_check({"path": "a.py"}, workspace=str(tmp_path))
    assert inside["ok"] is True
    secret = security_check({"api_key": "sk"}, workspace=str(tmp_path))
    assert secret["ok"] is False
    escape = security_check({"path": "/etc/passwd"}, workspace=str(tmp_path))
    assert escape["ok"] is False


def test_verify_bridge_maps_outcomes():
    assert verify([sys.executable, "-c", "print('ok')"])["verdict"] == "pass"
    assert verify([sys.executable, "-c", "raise SystemExit(2)"])["verdict"] == "fail"
    assert verify(["definitely-not-a-command-xyz"])["verdict"] == "error"
    with pytest.raises(ValueError):
        verify([])
