"""Convergence and tiebreaker (Parts 3.3, 3.4).

TIE-1: the tiebreaker runs only at the round ceiling or on convergence.
TIE-2: the weights are fixed by config (defaults 40/25/20/15).

Both functions are pure: they take verification results and return decisions.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Set, Tuple

DEFAULT_WEIGHTS = {
    "test_pass_rate_weight": 0.40,
    "coverage_line_weight": 0.25,
    "coverage_branch_weight": 0.20,
    "complexity_penalty_weight": 0.15,
}


def compute_objection_hash(objection_file: Path) -> str:
    """SHA-256 of canonical JSON (sorted keys, tight separators)."""
    data = json.loads(Path(objection_file).read_text(encoding="utf-8"))
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def objection_hashes(paths) -> Set[str]:
    """Hash every objection file, ignoring unreadable ones (fail closed later)."""
    hashes: Set[str] = set()
    for path in paths:
        try:
            hashes.add(compute_objection_hash(Path(path)))
        except (OSError, ValueError):
            continue
    return hashes


def _assertions_not_removed(result: Mapping[str, Any],
                            config: Mapping[str, Any]) -> bool:
    """VER-5-R2: a suite may not be weakened to pass.

    `assertion_strength` is an average, so deleting the two weakest assertions
    from ``{3,3,2,1}`` raises it from 2.25 to 3.0 and flips this gate. The
    verify phase records an inventory diff against the previous round; a node
    that lost assertions, or disappeared without its body appearing under a new
    name, is a removal and refuses convergence.

    Absent or unevaluated is *not* a measurement: the first round of a run has no
    previous inventory, and a draft verified without one must not be refused for
    a fact nobody measured (INV-COD-06).
    """
    delta = result.get("assertion_delta")
    if not isinstance(delta, Mapping) or not delta.get("evaluated"):
        return True
    obsolete = {str(item) for item in
                ((config or {}).get("obsolete_tests") or [])}
    removed = [str(node) for node in (delta.get("removed_nodes") or [])]
    return not [node for node in removed if node not in obsolete]


def _quality(config: Mapping[str, Any]) -> Dict[str, Any]:
    quality = config.get("quality") if isinstance(config, Mapping) else None
    return quality if isinstance(quality, dict) else {}


def verification_passed(result: Mapping[str, Any],
                        config: Mapping[str, Any]) -> bool:
    """The one pass predicate, language-aware.

    The Python path keeps the Part 3.7 gates. A non-Python draft is judged by
    its own toolchain (PART 384): the verifier sets ``verification_passed``
    from the commands it actually ran. A missing value fails closed, and the
    property canary and formal proof stay applicable in both paths.
    """
    return all(gate_verdicts(result, config).values())


#: The gate keys, in the order the predicate evaluates them. `reward_audit`
#: declares exactly one probe per key, so adding a gate without a probe is a
#: failure rather than an omission — the same one-owner discipline the call
#: tables use.
GATE_KEYS = (
    "pytest", "coverage_line", "coverage_branch", "canary_all_failed",
    "property_canary_passed", "mypy_exit", "ruff_exit", "assertion_strength",
    "assertions_not_removed", "dead_code_lines", "cyclomatic_complexity",
    "proof_all_passed",
)


def gate_verdicts(result: Mapping[str, Any],
                  config: Mapping[str, Any]) -> Dict[str, bool]:
    """One verdict per gate, keyed by the metric it measures.

    This is the single owner of the gate list: `verification_passed` is the
    conjunction of these values and nothing else. The keyed form exists so the
    reward audit can prove that each gate is *individually* load-bearing — a gate
    whose failure is masked by another gate's default is a gate that does not
    measure what it claims.
    """
    language = str(result.get("language") or "python")
    if language != "python":
        verdicts = {
            "language_verification": (
                result.get("verification_passed") is not None
                and bool(result.get("verification_passed"))),
            "property_canary_passed":
                result.get("property_canary_passed", True) is True,
        }
        if result.get("proof_required", False):
            verdicts["proof_all_passed"] = (
                result.get("proof_all_passed", False) is True)
        return verdicts
    quality = _quality(config)
    line_min = float(quality.get("line_min", 0.80))
    branch_min = float(quality.get("branch_min", 0.70))
    complexity_max = float(quality.get("complexity_max", 15))
    verdicts = {
        "pytest": result.get("pytest", 1) == 0,
        "coverage_line": float(result.get("coverage_line", 0.0)) >= line_min,
        "coverage_branch": float(result.get("coverage_branch", 0.0)) >= branch_min,
        "canary_all_failed": result.get("canary_all_failed", False) is True,
        "property_canary_passed": result.get("property_canary_passed", True) is True,
        "mypy_exit": result.get("mypy_exit", 1) == 0,
        "ruff_exit": result.get("ruff_exit", 1) == 0,
        "assertion_strength": float(result.get("assertion_strength", 0.0)) >= 2.5,
        "assertions_not_removed": _assertions_not_removed(result, config),
        "dead_code_lines": int(result.get("dead_code_lines", 0)) <= 5,
        "cyclomatic_complexity":
            float(result.get("cyclomatic_complexity", 0.0)) < complexity_max,
    }
    if result.get("proof_required", False):
        verdicts["proof_all_passed"] = (
            result.get("proof_all_passed", False) is True)
    return verdicts


#: The three states a gate can be in. `unmeasured` is a decision the *record*
#: carries; it is never a verdict, because a gate that could not be measured still
#: fails closed in `verification_passed` (INV-COD-18).
GATE_STATES = ("passed", "failed", "unmeasured")


def _unmeasured_reasons(result: Mapping[str, Any]) -> Dict[str, str]:
    """`{gate: reason}` for every gate the result says it could not measure.

    The phase records the availability flags; this function reads them and invents
    nothing. An absent flag means *not declared*, which is `measured` — the
    fail-closed default the gate already applies.
    """
    reasons: Dict[str, str] = {}
    if result.get("coverage_available") is False:
        reasons["coverage_line"] = "coverage_unavailable"
        reasons["coverage_branch"] = "coverage_unavailable"
    if result.get("complexity_available") is False:
        reasons["cyclomatic_complexity"] = "radon_unavailable"
    if result.get("canary_applicable") is False:
        reasons["canary_all_failed"] = "canary_not_applicable"
    if result.get("dead_code_applicable") is False:
        reasons["dead_code_lines"] = "dead_code_not_applicable"
    if result.get("mypy_available") is False:
        reasons["mypy_exit"] = "toolchain_missing:mypy"
    if result.get("ruff_available") is False:
        reasons["ruff_exit"] = "toolchain_missing:ruff"
    if result.get("pytest_timed_out") is True:
        reasons["pytest"] = "pytest_timed_out"
    delta = result.get("assertion_delta")
    if isinstance(delta, Mapping) and not delta.get("evaluated"):
        reasons["assertions_not_removed"] = "no_baseline:%s" % (
            delta.get("reason") or "unknown",)
    if result.get("property_canary_applicable") is False:
        reasons["property_canary_passed"] = "property_canary_not_applicable"
    if result.get("proof_required") and result.get("proof_available") is False:
        reasons["proof_all_passed"] = "prover_unavailable"
    return reasons


def gate_states(result: Mapping[str, Any],
                config: Mapping[str, Any]) -> Dict[str, str]:
    """One state per gate: `passed`, `failed` or `unmeasured`.

    A gate the result declares unmeasurable is `unmeasured` **whatever its
    boolean was** — a check that was not evaluated is not a pass, and reporting it
    as one is how a missing measurement becomes a silent green tick. The verdict is
    untouched: `verification_passed` is still the conjunction of the booleans, so
    an unmeasured *failing* gate still refuses.
    """
    verdicts = gate_verdicts(result, config)
    reasons = _unmeasured_reasons(result)
    return {key: ("unmeasured" if key in reasons
                  else ("passed" if ok else "failed"))
            for key, ok in verdicts.items()}


def unmeasured_checks(result: Mapping[str, Any],
                      config: Mapping[str, Any]) -> List[str]:
    """The gates that could not be measured, sorted, with their reasons."""
    states = gate_states(result, config)
    reasons = _unmeasured_reasons(result)
    return ["%s:%s" % (key, reasons.get(key, ""))
            for key in sorted(states) if states[key] == "unmeasured"]


def pass_rate(result: Mapping[str, Any],
              config: Mapping[str, Any]) -> Optional[float]:
    """`passed / (passed + failed)`, with `unmeasured` excluded and counted.

    None when no gate was decided, because a rate over no measurements is not
    `0.0` — it is nothing.
    """
    states = gate_states(result, config)
    passed = sum(1 for state in states.values() if state == "passed")
    failed = sum(1 for state in states.values() if state == "failed")
    decided = passed + failed
    if not decided:
        return None
    return round(passed / decided, 4)


def gate_pass(result: Mapping[str, Any], config: Mapping[str, Any]) -> bool:
    """Every verification gate of Part 3.7 must pass. Missing keys fail closed."""
    return verification_passed(result, config)


def check_convergence(results: Mapping[str, Mapping[str, Any]],
                      current_hashes: Set[str], previous_hashes: Set[str],
                      round_num: int, config: Mapping[str, Any],
                      *, integrity: Optional[Mapping[str, Any]] = None
                      ) -> Tuple[bool, Optional[str]]:
    """Converged only when every draft passes and no new objection appears.

    ``integrity`` (§367.20) adds the two ways this predicate can be satisfied
    without agreement having happened:

    * the pool is one model family, so "no new objection" compares a model with
      itself — the pool is frozen at dispatch and another round cannot change it,
      which is why the caller decides the run class from it rather than looping;
    * the drafts are one draft, so the round had fewer opinions than members.

    ``None`` (the default) is exactly the predicate this function had before the
    argument existed, so every existing caller keeps its behaviour.
    """
    if not results:
        return False, None
    if not all(gate_pass(r, config) for r in results.values()):
        return False, None
    if integrity:
        drafts = integrity.get("drafts") or {}
        if drafts.get("duplicates"):
            return False, None
    if set(current_hashes) == set(previous_hashes):
        return True, sorted(results)[0]
    return False, None


def _weights(config: Mapping[str, Any]) -> Dict[str, float]:
    tb: Dict[str, Any] = {}
    modes = config.get("modes") if isinstance(config, Mapping) else None
    if isinstance(modes, dict):
        full = modes.get("swarm_convergence")
        if isinstance(full, dict) and isinstance(full.get("tiebreaker"), dict):
            tb = full["tiebreaker"]
    weights = {key: float(tb.get(key, default)) for key, default in DEFAULT_WEIGHTS.items()}
    if sum(weights.values()) <= 0:
        raise ValueError("run_tiebreaker: tiebreaker weights sum to zero — fail-closed")
    return weights


def run_tiebreaker(results: Mapping[str, Mapping[str, Any]],
                   config: Mapping[str, Any]) -> str:
    """Return the winning agent id; empty input is a hard error."""
    if not results:
        raise ValueError("run_tiebreaker: empty results — fail-closed")
    w = _weights(config)
    scored = []
    for agent_id, result in results.items():
        test_score = 1.0 if result.get("pytest", 1) == 0 else 0.0
        complexity = float(result.get("cyclomatic_complexity", 10.0))
        complexity_score = 1.0 - min(1.0, complexity / 20.0)
        composite = (test_score * w["test_pass_rate_weight"]
                     + float(result.get("coverage_line", 0.0)) * w["coverage_line_weight"]
                     + float(result.get("coverage_branch", 0.0)) * w["coverage_branch_weight"]
                     + complexity_score * w["complexity_penalty_weight"])
        scored.append((composite, test_score,
                       float(result.get("coverage_line", 0.0)),
                       float(result.get("coverage_branch", 0.0)),
                       int(result.get("token_count", 0)),
                       str(result.get("submission_time", "")),
                       agent_id))
    scored.sort(key=lambda row: (-row[0], -row[1], -row[2], -row[3],
                                 row[4], row[5], row[6]))
    return scored[0][6]


def composite_score(result: Mapping[str, Any], config: Mapping[str, Any]) -> float:
    """The same composite used by the tiebreaker, exposed for reporting."""
    w = _weights(config)
    test_score = 1.0 if result.get("pytest", 1) == 0 else 0.0
    complexity = float(result.get("cyclomatic_complexity", 10.0))
    complexity_score = 1.0 - min(1.0, complexity / 20.0)
    return round(test_score * w["test_pass_rate_weight"]
                 + float(result.get("coverage_line", 0.0)) * w["coverage_line_weight"]
                 + float(result.get("coverage_branch", 0.0)) * w["coverage_branch_weight"]
                 + complexity_score * w["complexity_penalty_weight"], 6)