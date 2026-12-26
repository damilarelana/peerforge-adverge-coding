"""COD-06: the reward-shape audit is real, and it is not vacuous.

`adverge/verification/reward_audit.py` answers two questions about the real pass
predicate: is every gate individually load-bearing, and is each declared cheat
actually caught. A green audit means nothing unless breaking it turns it red, so
each test below breaks exactly one thing.

The pairing that matters is the last two: the cheat that deletes assertions to
raise the average must be caught by `assertions_not_removed` (this is COD-01's
regression, kept permanently), and the same deletion *declared obsolete* must be
admitted — otherwise the escape hatch is a lie in the other direction.
"""
from __future__ import annotations

import itertools
import sys

from adverge.convergence import GATE_KEYS, gate_verdicts, verification_passed
from adverge.verification import reward_audit as ra


def test_the_audit_passes_on_the_real_predicate():
    report = ra.audit()
    assert report["findings"] == [], report["findings"]
    assert report["gates"] == len(GATE_KEYS)
    assert report["probes"] == len(ra.ISOLATED) + len(ra.COMPOSITE)
    assert ra.main([]) == 0


def test_every_gate_is_individually_load_bearing():
    """Breaking one gate's inputs must fail that gate and no other.

    A gate masked by another gate's default measures nothing: the conjunction
    would be red for the wrong reason and green for the wrong reason.
    """
    for probe in ra.ISOLATED:
        base = ra.LANGUAGE_GOOD if probe.get("language") else ra.GOOD
        verdicts = gate_verdicts(ra._merged(base, probe["override"]), ra.CONFIG)
        failing = sorted(key for key, ok in verdicts.items() if not ok)
        assert failing == [probe["key"]], (probe["key"], failing)


def test_the_control_is_clean_so_the_audit_cannot_pass_by_failing_everything():
    assert all(gate_verdicts(ra.GOOD, ra.CONFIG).values())
    assert verification_passed(ra.GOOD, ra.CONFIG) is True
    assert all(gate_verdicts(ra.LANGUAGE_GOOD, ra.CONFIG).values())


def test_a_gate_without_a_probe_is_reported():
    probes = [row for row in ra.ISOLATED if row["key"] != "cyclomatic_complexity"]
    report = ra.audit(isolated=probes)
    assert any("unprobed_gate: cyclomatic_complexity" in finding
               for finding in report["findings"]), report["findings"]


def test_a_probe_for_a_gate_that_does_not_exist_is_reported():
    extra = dict(ra.ISOLATED[0], key="imaginary_metric")
    report = ra.audit(isolated=list(ra.ISOLATED) + [extra])
    assert any("unknown_gate: imaginary_metric" in finding
               for finding in report["findings"]), report["findings"]


def test_a_misdeclared_composite_set_is_reported():
    broken = [dict(row) for row in ra.COMPOSITE]
    broken[1]["expected_failing"] = ["pytest"]
    report = ra.audit(composite=broken)
    assert any("probe_misdeclared" in finding for finding in report["findings"])


def test_the_deletion_cheat_is_caught_and_the_declared_exception_is_honoured():
    by_name = {row["name"]: row for row in ra.COMPOSITE}
    cheat = by_name["raise-the-average-by-deleting"]
    result = ra._merged(ra.GOOD, cheat["result"])
    failing = sorted(key for key, ok in gate_verdicts(result, ra.CONFIG).items()
                     if not ok)
    assert failing == ["assertions_not_removed"]
    assert verification_passed(result, ra.CONFIG) is False

    excused = by_name["declare-the-removal-obsolete"]
    result = ra._merged(ra.GOOD, excused["result"])
    config = ra._merged(ra.CONFIG, excused["config"])
    assert verification_passed(result, config) is True


def test_the_refactor_matches_the_original_expression_list():
    """`gate_verdicts` replaced a literal list. The list is reproduced here.

    This is the pin for behaviour parity: for every combination of the inputs the
    eleven Python gates read, the conjunction over the keyed map must equal the
    conjunction over the original expression list, and so must the non-Python
    branch.
    """
    from adverge.convergence import _assertions_not_removed, _quality

    def original(result, config):
        if str(result.get("language") or "python") != "python":
            if result.get("verification_passed") is None:
                return False
            ok = bool(result.get("verification_passed"))
            if result.get("property_canary_passed", True) is not True:
                ok = False
            if result.get("proof_required", False):
                ok = ok and result.get("proof_all_passed", False) is True
            return ok
        quality = _quality(config)
        line_min = float(quality.get("line_min", 0.80))
        branch_min = float(quality.get("branch_min", 0.70))
        complexity_max = float(quality.get("complexity_max", 15))
        checks = [
            result.get("pytest", 1) == 0,
            float(result.get("coverage_line", 0.0)) >= line_min,
            float(result.get("coverage_branch", 0.0)) >= branch_min,
            result.get("canary_all_failed", False) is True,
            result.get("property_canary_passed", True) is True,
            result.get("mypy_exit", 1) == 0,
            result.get("ruff_exit", 1) == 0,
            float(result.get("assertion_strength", 0.0)) >= 2.5,
            _assertions_not_removed(result, config),
            int(result.get("dead_code_lines", 0)) <= 5,
            float(result.get("cyclomatic_complexity", 0.0)) < complexity_max,
        ]
        if result.get("proof_required", False):
            checks.append(result.get("proof_all_passed", False) is True)
        return all(checks)

    values = {
        "pytest": [0, 1],
        "coverage_line": [0.0, 0.9],
        "coverage_branch": [0.0, 0.8],
        "canary_all_failed": [True, False],
        "property_canary_passed": [True, False],
        "mypy_exit": [0, 1],
        "ruff_exit": [0, 1],
        "assertion_strength": [1.0, 3.0],
        "dead_code_lines": [0, 9],
        "cyclomatic_complexity": [3.0, 99.0],
        "proof_required": [True, False],
        "proof_all_passed": [True, False],
    }
    configs = ({}, {"quality": {}},
               {"quality": {"line_min": 0.5, "branch_min": 0.4,
                            "complexity_max": 50}})
    compared = 0
    for combo in itertools.product(*values.values()):
        result = dict(zip(values, combo))
        for config in configs:
            compared += 1
            assert original(result, config) == verification_passed(result, config)
    assert compared >= 4096, compared

    for language in ("typescript", "rust", "go"):
        for flag in (None, True, False):
            for canary in (True, False):
                for required in (True, False):
                    for proof in (True, False):
                        result = {"language": language,
                                  "verification_passed": flag,
                                  "property_canary_passed": canary,
                                  "proof_required": required,
                                  "proof_all_passed": proof}
                        assert original(result, {}) == verification_passed(
                            result, {})
