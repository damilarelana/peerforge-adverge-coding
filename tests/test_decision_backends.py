"""Decision primitives, backends, routing, local JEV, and splitting."""
from __future__ import annotations

import pytest

from adverge.decision.adapter import normalise
from adverge.decision.deterministic import DeterministicBackend
from adverge.decision.interface import check
from adverge.decision.jev_local import decide as jev_decide
from adverge.decision.local_verdict import assemble
from adverge.decision.null import NullBackend
from adverge.decision.primitives import Verdict
from adverge.decision.router import DecisionRouter
from adverge.decisions.backend import BackendFacade
from adverge.decisions.local_jv_stub import decide as stub_decide
from adverge.decisions.split import split
from adverge.decisions.types import Answer, Question
from adverge.decisions.typesafe_backend import TypeSafeBackend


def test_verdict_requires_reason_and_evidence():
    with pytest.raises(ValueError):
        Verdict("accept", "", ["e"])
    with pytest.raises(ValueError):
        Verdict("accept", "because", [])
    with pytest.raises(ValueError):
        Verdict("maybe", "because", ["e"])
    assert Verdict("defer", "unclear", ["e"]).as_dict()["verdict"] == "defer"


def test_deterministic_backend_takes_the_first_match():
    backend = DeterministicBackend([
        {"id": "low", "priority": 0, "when": lambda q: True, "then": "accept"},
        {"id": "high", "priority": 5, "when": lambda q: q.get("bad"), "then": "reject"},
    ])
    assert backend.decide({"bad": True})["rule"] == "high"
    assert backend.decide({})["rule"] == "low"
    empty = DeterministicBackend([]).decide({})
    assert empty["verdict"] == "defer"
    exploding = DeterministicBackend([
        {"id": "boom", "when": lambda q: 1 / 0, "then": "accept"}]).decide({})
    assert exploding["verdict"] == "defer"


def test_null_backend_fails_closed():
    answer = NullBackend().decide({})
    assert answer["verdict"] == "defer" and "no decision backend" in answer["reason"]


def test_local_verdict_combines_outcomes():
    assert assemble([{"id": "a", "outcome": "pass"}])["verdict"] == "accept"
    assert assemble([{"id": "a", "outcome": "fail"}])["verdict"] == "reject"
    assert assemble([{"id": "a", "outcome": "defer"}])["verdict"] == "defer"
    assert assemble([])["verdict"] == "defer"


def test_router_falls_back_and_names_the_backend():
    router = DecisionRouter([DeterministicBackend([])])
    answer = router.decide("ghost", {})
    assert answer["backend"] == "null" and answer["requested"] == "ghost"
    assert "deterministic" in router.names()
    assert check(DeterministicBackend([]))["ok"] is True
    assert check(object())["ok"] is False


def test_adapter_never_coerces_an_unknown_verdict():
    assert normalise({"verdict": "maybe", "reason": "x"})["verdict"] == "defer"
    assert normalise({"verdict": "ACCEPT", "reason": "x"})["verdict"] == "accept"


def test_jev_local_defers_inside_the_band():
    report = jev_decide([{"id": "a", "value": 0.5}, {"id": "b", "value": 0.2}],
                        threshold=0.1)
    assert report["verdict"] == "accept" and report["choice"] == "a"
    assert jev_decide([{"id": "a", "value": 0.0}], threshold=0.1)["verdict"] == "defer"
    assert jev_decide([])["verdict"] == "defer"


def test_typesafe_and_alias_backends():
    backend = TypeSafeBackend()
    assert backend.decide({"verdict": "accept", "reason": "ok"})["validated"] is True
    strict = TypeSafeBackend(fields=["verdict", "reason", "evidence", "missing"])
    assert strict.decide({"verdict": "accept", "reason": "ok"})["verdict"] == "defer"
    assert Question("q1", "prompt").facts == {}
    with pytest.raises(ValueError):
        Answer("maybe", "x")
    with pytest.raises(ValueError):
        Question("", "p")


def test_split_and_stub_and_facade():
    report = split({"id": "q"}, parts=[{"verdict": "accept"}, {"verdict": "reject"}])
    assert report["verdict"] == "reject"
    assert split({"id": "q"}, parts=[{"verdict": "accept"}])["verdict"] == "accept"
    assert stub_decide({"id": "q"})["verdict"] == "defer"
    facade = BackendFacade([DeterministicBackend([])])
    answer = facade.decide("ghost", {})
    assert answer["fallback"] is True and answer["verdict"] == "defer"
