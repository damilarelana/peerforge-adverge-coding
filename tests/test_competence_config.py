"""Config validator and information gain tests (Part 209)."""
from __future__ import annotations

import pytest

from adverge.competence.config_validator import MISSING, Problem, Rule, lookup, validate
from adverge.competence.info_gain import Outcome, InfoGainError, entropy, expected_gain, posterior

RULES = (
    Rule("mode", "str", choices=("swarm_solo", "swarm_convergence")),
    Rule("meta.max_cost_per_run", "number", minimum=0.0, required=False),
    Rule("agents", "list", minimum=1),
)


def test_valid_config_passes():
    report = validate({"mode": "swarm_convergence", "agents": [{"id": "opencode"}],
                       "meta": {"max_cost_per_run": 3.0}}, RULES)
    assert report["ok"] is True
    assert report["problems"] == []
    assert report["checked"] == 3


def test_all_problems_reported_in_one_pass():
    report = validate({"mode": "ten_ac", "agents": [],
                       "meta": {"max_cost_per_run": -1}}, RULES)
    assert report["ok"] is False
    got = {(row.path, row.problem) for row in report["problems"]}
    want = {("mode", "not-allowed"), ("meta.max_cost_per_run", "below-minimum"),
            ("agents", "below-minimum")}
    assert got == want


def test_missing_required_and_optional_keys():
    report = validate({"mode": "swarm_convergence"}, RULES)
    assert [(row.path, row.problem) for row in report["problems"]] == [
        ("agents", "missing")]
    assert lookup({}, "meta.max_cost_per_run") is MISSING


def test_wrong_types_reported_not_coerced():
    report = validate({"mode": 1, "agents": "opencode",
                       "meta": {"max_cost_per_run": "3"}}, RULES)
    by_path = {row.path: row for row in report["problems"]}
    assert by_path["mode"].problem == "wrong-type"
    assert by_path["agents"].problem == "wrong-type"
    assert by_path["meta.max_cost_per_run"].problem == "wrong-type"
    assert len(by_path) == 3


def test_unknown_kind_raises():
    with pytest.raises(ValueError):
        validate({"x": 1}, (Rule("x", "nonsense"),))


def test_problem_serialises():
    assert Problem("mode", "missing", "str", None).as_dict() == {"path": "mode",
        "problem": "missing", "expected": "str", "found": None}


def test_entropy_of_a_sure_thing_is_zero():
    assert entropy({"a": 1.0}) == 0.0
    assert abs(entropy({"a": 1, "b": 1}) - 1.0) < 1e-9


def test_entropy_rejects_an_empty_distribution():
    with pytest.raises(InfoGainError):
        entropy({})


def test_posterior_requires_support():
    with pytest.raises(InfoGainError):
        posterior({"a": 1.0}, {"a": 0.0})
    assert posterior({"a": 1.0}, {"a": 1.0}) == {"a": 1.0}


def test_confirming_outcome_resolves_all_uncertainty():
    prior = {"a": 2, "b": 3}
    sure = Outcome("confirms", 1.0, {"a": 1.0, "b": 0.0})
    gain = expected_gain(prior, [sure])
    assert gain["expected_gain"] > 0.0  # a certain outcome has full entropy
    assert gain["outcomes"][0]["gain"] > 0.0


def test_uninformative_outcome_has_no_gain():
    prior = {"a": 2, "b": 3}
    witness = Outcome("witness", 1.0, {"a": 0.5, "b": 0.5})
    gain = expected_gain(prior, [witness])
    assert gain["expected_gain"] == 0.0  # 50/50 leaves H unchanged
    assert gain["best_outcome"]["outcome"] == "witness"


def test_expected_gain_rejects_bad_probability():
    with pytest.raises(InfoGainError):
        expected_gain({"a": 1.0}, [Outcome("x", 1.5, {"a": 1.0})])

