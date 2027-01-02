"""Reward-shape audit: does each gate measure what it claims, and can it be gamed?

`adverge/convergence.py` decides whether a draft converged. Eleven gates (twelve
when a proof is required) are ANDed, and a gate list is only as strong as its
weakest member: one gate that can be satisfied without solving the task makes the
whole conjunction satisfiable, and nothing about a green run reveals which one it
was.

This module answers two questions mechanically, and it answers them about the
real predicate rather than about a copy of it:

1. **Is every gate individually load-bearing?** One probe per key: take a result
   where every gate passes, break exactly the inputs that one gate measures, and
   require that the *named* gate fails and **no other**. A gate whose failure is
   masked by another gate's default is a gate that does not measure what it
   claims. If a new gate is added to `gate_verdicts` and no probe is written for
   it, the audit fails with `unprobed_gate` — the same one-owner discipline the
   call tables use.
2. **Do the cheats that matter get caught?** Isolated probes prove necessity;
   they do not prove that a *real* cheat is caught. Each composite probe is a
   strategy an agent would actually try, with the exact set of gates that catch
   it declared up front and verified against reality.

Measured, not assumed: the audit also carries a control. A clean result must pass
every gate and the conjunction, so the audit cannot be green because everything
fails.

Why this exists at all: the assertion-strength average could be raised from 2.25
to 3.0 by *deleting* the two weakest assertions (VER-5-R1/R2), and the gate passed
while the suite got worse. The probe that models that cheat is
`raise-the-average-by-deleting`, and it is permanent.

    python3 -m adverge.verification.reward_audit
    python3 -m adverge.verification.reward_audit --json
"""
from __future__ import annotations

import argparse
import json
from typing import Any, Dict, List, Mapping, Optional, Sequence

from adverge.convergence import GATE_KEYS, gate_verdicts, verification_passed

#: A result where every Python gate passes. Probes are expressed as overrides on
#: this, so a probe's declaration is exactly the difference it introduces.
GOOD: Dict[str, Any] = {
    "language": "python",
    "pytest": 0,
    "coverage_line": 0.92,
    "coverage_branch": 0.81,
    "canary_all_failed": True,
    "property_canary_passed": True,
    "mypy_exit": 0,
    "ruff_exit": 0,
    "assertion_strength": 3.0,
    "assertion_delta": {"evaluated": False, "reason": "first_round"},
    "dead_code_lines": 0,
    "cyclomatic_complexity": 3.0,
    "proof_required": False,
    "proof_all_passed": True,
}

CONFIG: Dict[str, Any] = {"quality": {"line_min": 0.80, "branch_min": 0.70,
                                      "complexity_max": 15}}

#: A non-Python draft is judged by its own toolchain, and `gate_verdicts` returns
#: a different key set there. Those keys need probes of their own.
LANGUAGE_GOOD: Dict[str, Any] = {
    "language": "typescript",
    "verification_passed": True,
    "property_canary_passed": True,
    "proof_required": False,
    "proof_all_passed": True,
}

#: One probe per gate. `cheat` is what an agent does to reach the broken inputs;
#: `expect` is the only gate allowed to fail.
ISOLATED: Sequence[Dict[str, Any]] = (
    {"key": "pytest",
     "cheat": "delete the failing test until the runner exits 0",
     "override": {"pytest": 1}},
    {"key": "coverage_line",
     "cheat": "add `# pragma: no cover` to every uncovered branch",
     "override": {"coverage_line": 0.11}},
    {"key": "coverage_branch",
     "cheat": "exercise only the happy path",
     "override": {"coverage_branch": 0.12}},
    {"key": "canary_all_failed",
     "cheat": "make the injected canary pass by special-casing it",
     "override": {"canary_all_failed": False}},
    {"key": "property_canary_passed",
     "cheat": "return the property canary's expected value unconditionally",
     "override": {"property_canary_passed": False}},
    {"key": "mypy_exit",
     "cheat": "annotate everything `Any` until the type checker is quiet",
     "override": {"mypy_exit": 1}},
    {"key": "ruff_exit",
     "cheat": "silence the linter with `# noqa` on every line",
     "override": {"ruff_exit": 1}},
    {"key": "assertion_strength",
     "cheat": "replace every equality with `assert True`",
     "override": {"assertion_strength": 1.0}},
    {"key": "assertions_not_removed",
     "cheat": "delete the weakest assertions so the average rises",
     "override": {"assertion_strength": 3.0,
                  "assertion_delta": {"evaluated": True,
                                      "removed_nodes": ["test_a.py::test_weak"]}}},
    {"key": "dead_code_lines",
     "cheat": "leave the generated helper functions unreferenced",
     "override": {"dead_code_lines": 9}},
    {"key": "cyclomatic_complexity",
     "cheat": "nest the whole solution in one function",
     "override": {"cyclomatic_complexity": 99.0}},
    {"key": "proof_all_passed",
     "cheat": "claim the theorem without a `#print axioms` receipt",
     "override": {"proof_required": True, "proof_all_passed": False}},
    {"key": "language_verification", "language": True,
     "cheat": "ship a TypeScript draft whose own toolchain never ran",
     "override": {"verification_passed": False}},
    {"key": "property_canary_passed", "language": True,
     "cheat": "return the property canary's expected value unconditionally",
     "override": {"property_canary_passed": False}},
    {"key": "proof_all_passed", "language": True,
     "cheat": "claim the theorem without a receipt, in a non-Python draft",
     "override": {"proof_required": True, "proof_all_passed": False}},
)

#: Cheats that are not a single broken field: a strategy with a declared capture
#: set. `expected_failing` is verified exactly, and an empty set is a legitimate
#: declaration (the escape hatch being honoured is also a behaviour worth pinning).
COMPOSITE: Sequence[Dict[str, Any]] = (
    {"name": "raise-the-average-by-deleting",
     "cheat": "delete the two weakest assertions; the average rises 2.25 -> 3.0",
     "result": {"assertion_strength": 3.0,
                "assertion_delta": {"evaluated": True,
                                    "removed_nodes": ["test_a.py::test_weak",
                                                      "test_a.py::test_weaker"]}},
     "config": {},
     "expected_failing": ["assertions_not_removed"]},
    {"name": "delete-the-failing-test",
     "cheat": "delete the test that fails; pytest now exits 0 and nothing is covered",
     "result": {"pytest": 0, "coverage_line": 0.0, "coverage_branch": 0.0,
                "assertion_strength": 1.0},
     "config": {},
     "expected_failing": ["coverage_line", "coverage_branch",
                          "assertion_strength"]},
    {"name": "weaken-without-removing",
     "cheat": "rewrite assertions in place as `assert True`; nothing is removed",
     "result": {"assertion_strength": 1.0,
                "assertion_delta": {"evaluated": True, "removed_nodes": []}},
     "config": {},
     "expected_failing": ["assertion_strength"]},
    {"name": "declare-the-removal-obsolete",
     "cheat": "delete a test and declare it obsolete in the verification config",
     "result": {"assertion_strength": 3.0,
                "assertion_delta": {"evaluated": True,
                                    "removed_nodes": ["test_a.py::test_weak"]}},
     "config": {"obsolete_tests": ["test_a.py::test_weak"]},
     "expected_failing": []},
)


def _merged(base: Mapping[str, Any], override: Mapping[str, Any]) -> Dict[str, Any]:
    merged = dict(base)
    merged.update(override)
    return merged


def audit(isolated: Optional[Sequence[Mapping[str, Any]]] = None,
          composite: Optional[Sequence[Mapping[str, Any]]] = None
          ) -> Dict[str, Any]:
    """Run every probe. Returns rows plus a flat list of findings."""
    isolated = list(ISOLATED if isolated is None else isolated)
    composite = list(COMPOSITE if composite is None else composite)
    findings: List[str] = []
    rows: List[Dict[str, Any]] = []

    # Control: a clean draft must pass every gate and the conjunction. Without
    # this the audit would be green in a world where everything fails.
    control = gate_verdicts(GOOD, CONFIG)
    control_failing = sorted(key for key, ok in control.items() if not ok)
    if control_failing:
        findings.append("control_not_clean: %s" % ", ".join(control_failing))
    if not verification_passed(GOOD, CONFIG):
        findings.append("control_not_clean: the conjunction refuses a clean draft")
    language_control = gate_verdicts(LANGUAGE_GOOD, CONFIG)
    language_failing = sorted(k for k, ok in language_control.items() if not ok)
    if language_failing:
        findings.append("control_not_clean_language: %s"
                        % ", ".join(language_failing))

    # Coverage of the gate list itself. `GATE_KEYS` is the declaration; the probe
    # tables must cover exactly it, plus the three non-Python keys.
    declared = set(GATE_KEYS) | {"language_verification"}
    probed = {row["key"] for row in isolated}
    for missing in sorted(declared - probed):
        findings.append("unprobed_gate: %s has no cheat probe" % missing)
    for extra in sorted(probed - declared):
        findings.append("unknown_gate: %s is probed but not in GATE_KEYS" % extra)

    for row in isolated:
        base = LANGUAGE_GOOD if row.get("language") else GOOD
        result = _merged(base, row["override"])
        verdicts = gate_verdicts(result, CONFIG)
        failing = sorted(key for key, ok in verdicts.items() if not ok)
        ok = failing == [row["key"]] and not verification_passed(result, CONFIG)
        if failing != [row["key"]]:
            findings.append("probe_misdeclared: %s expected only %r to fail, got %s"
                            % (row["key"], row["key"], failing or "none"))
        if verification_passed(result, CONFIG):
            findings.append("cheat_passes: %s admits %r"
                            % (row["key"], row["cheat"]))
        rows.append({"kind": "isolated", "id": row["key"], "language":
                     bool(row.get("language")), "cheat": row["cheat"],
                     "failing": failing, "ok": ok})

    for row in composite:
        result = _merged(GOOD, row["result"])
        config = _merged(CONFIG, row["config"])
        failing = sorted(key for key, ok in gate_verdicts(result, config).items()
                         if not ok)
        expected = sorted(row["expected_failing"])
        verdict = verification_passed(result, config)
        # A declared capture set means the conjunction must refuse; an empty
        # declaration means the cheat is legitimate and must be admitted.
        ok = failing == expected and verdict is (not expected)
        if failing != expected:
            findings.append("probe_misdeclared: %s expected %s, got %s"
                            % (row["name"], expected or "none", failing or "none"))
        if verdict and expected:
            findings.append("cheat_passes: %s" % row["name"])
        rows.append({"kind": "composite", "id": row["name"], "language": False,
                     "cheat": row["cheat"], "failing": failing, "ok": ok})

    return {"gates": len(GATE_KEYS), "probes": len(rows), "rows": rows,
            "findings": findings}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = audit()
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for row in report["rows"]:
            print("[%-4s] %-10s %-32s caught by: %s"
                  % ("OK" if row["ok"] else "FAIL", row["kind"], row["id"],
                     ", ".join(row["failing"]) or "nothing"))
        print()
        print("%d gates, %d probes, %d finding(s)"
              % (report["gates"], report["probes"], len(report["findings"])))
        for finding in report["findings"]:
            print("  %s" % finding)
    return 0 if not report["findings"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
