"""CRITIQUE phase (Part 3.2, Part 130).

Every agent critiques every *other* draft. Self-critique is rejected. Each
objection carries a stable id, severity, lens, evidence and suggestion; the
canonical JSON of the whole set is what convergence hashes.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Mapping

from adverge.phases.generate import extract_blocks
from adverge.phases.workspace import critique_workspace

LENSES = ("correctness", "security", "performance", "readability", "generality")

# Severity order for reporting; only high/medium block convergence.
SEVERITY_RANK = {"low": 1, "medium": 2, "high": 3}


def assign_lens(agent_id: str, index: int) -> str:
    return LENSES[index % len(LENSES)]


def _objection(target: str, lens: str, severity: str, evidence: str,
               suggestion: str) -> Dict[str, Any]:
    material = "%s|%s|%s|%s" % (target, lens, severity, evidence.strip())
    return {
        "id": hashlib.sha256(material.encode("utf-8")).hexdigest()[:16],
        "target_agent": target,
        "lens": lens,
        "severity": severity if severity in SEVERITY_RANK else "medium",
        "evidence": evidence.strip()[:500],
        "suggestion": suggestion.strip()[:500],
    }


def critique_draft(target_agent: str, draft: str, lens: str) -> List[Dict[str, Any]]:
    """Deterministic, evidence-cited objections for one draft."""
    impl_blocks, test_blocks = extract_blocks(draft)
    implementation = "\n".join(impl_blocks)
    tests = "\n".join(test_blocks)
    objections: List[Dict[str, Any]] = []

    for marker in ("TODO", "FIXME", "XXX"):
        if marker in implementation:
            objections.append(_objection(
                target_agent, lens, "medium",
                "contains %s marker" % marker,
                "resolve the %s and remove the marker" % marker))
            break
    if re.search(r"^\s*except\s*:", implementation, re.MULTILINE):
        objections.append(_objection(
            target_agent, "security", "high", "bare except clause",
            "catch Exception (or a specific error) and handle it explicitly"))
    if re.search(r"\b(eval|exec)\s*\(", implementation):
        objections.append(_objection(
            target_agent, "security", "high", "dynamic code execution",
            "remove eval/exec; parse the input instead"))
    if re.search(r"\bassert\s+True\b", tests):
        objections.append(_objection(
            target_agent, "correctness", "high", "tautological assertion",
            "assert a concrete expected value"))
    if not tests.strip():
        objections.append(_objection(
            target_agent, "correctness", "high", "no tests in the draft",
            "add tests that exercise every public function"))
    try:
        tree = ast.parse(implementation)
    except SyntaxError as exc:
        objections.append(_objection(
            target_agent, "correctness", "high",
            "implementation does not parse: line %s" % exc.lineno,
            "fix the syntax error"))
        return objections
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    for fn in functions:
        body = [n for n in fn.body if not isinstance(n, ast.Expr)
                or not isinstance(n.value, ast.Constant)]
        if not body or all(isinstance(n, ast.Pass) for n in body):
            objections.append(_objection(
                target_agent, "correctness", "high",
                "function %s has no behaviour" % fn.name,
                "implement %s or remove it" % fn.name))
        if not ast.get_docstring(fn):
            objections.append(_objection(
                target_agent, "readability", "low",
                "function %s has no docstring" % fn.name,
                "add a one-line docstring stating the contract"))
        if not fn.returns:
            objections.append(_objection(
                target_agent, "generality", "low",
                "function %s has no return annotation" % fn.name,
                "annotate the return type"))
        for arg in fn.args.args:
            if arg.annotation is None and arg.arg not in ("self", "cls"):
                objections.append(_objection(
                    target_agent, "generality", "low",
                    "parameter %s of %s is unannotated" % (arg.arg, fn.name),
                    "annotate %s" % arg.arg))
    if len(functions) > 10:
        objections.append(_objection(
            target_agent, "performance", "low",
            "%d public functions in one module" % len(functions),
            "split the module by responsibility"))
    return objections


def critique(task_id: str, agents: List[str], drafts: Mapping[str, str],
             stage: int, round_num: int, *, base=None) -> Dict[str, List[Dict[str, Any]]]:
    """Return {critic_id: [objections]}; writes each set to its workspace."""
    by_critic: Dict[str, List[Dict[str, Any]]] = {}
    for index, critic in enumerate(agents):
        lens = assign_lens(critic, index)
        objections: List[Dict[str, Any]] = []
        for target, draft in drafts.items():
            if target == critic:
                continue  # no self-critique (Part 3.2)
            objections.extend(critique_draft(target, draft, lens))
        by_critic[critic] = objections
        ws = critique_workspace(task_id, stage, round_num, critic, base=base)
        (ws / "objections.json").write_text(
            json.dumps(objections, indent=2, sort_keys=True), encoding="utf-8")
    return by_critic


def objection_hashes(by_critic: Mapping[str, List[Dict[str, Any]]]) -> set[str]:
    """One hash per critic set, canonicalised (Part 3.3)."""
    hashes = set()
    for objections in by_critic.values():
        canonical = json.dumps(objections, sort_keys=True, separators=(",", ":"))
        hashes.add(hashlib.sha256(canonical.encode("utf-8")).hexdigest())
    return hashes


def blocking(objections: List[Dict[str, Any]], minimum: str = "medium") -> List[Dict[str, Any]]:
    """Objections at or above ``minimum`` severity."""
    threshold = SEVERITY_RANK.get(minimum, 2)
    return [o for o in objections if SEVERITY_RANK.get(o["severity"], 2) >= threshold]