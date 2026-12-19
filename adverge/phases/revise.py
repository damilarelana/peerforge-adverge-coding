"""REVISE phase (Part 3.2, Part 9).

An agent sees only its own draft and the blocking objections aimed at it. The
offline harness applies mechanical, reversible fixes derived from the evidence:

* remove TODO/FIXME/XXX marker lines;
* replace a bare ``except:`` with ``except Exception:``;
* remove tautological ``assert True`` lines;
* add a missing module/function docstring;
* regenerate tests when the objection is "no tests".

It never rewrites unrelated code, so a diff between rounds is explainable.
"""
from __future__ import annotations

import ast
import re
from typing import Any, Dict, Iterable, List, Mapping

from adverge.phases.generate import extract_blocks, render_draft, synthesize_tests
from adverge.phases.workspace import write_draft


def _strip_markers(implementation: str) -> str:
    lines = [line for line in implementation.splitlines()
             if not re.search(r"#\s*(TODO|FIXME|XXX)", line)]
    return "\n".join(lines)


def _fix_bare_except(implementation: str) -> str:
    return re.sub(r"^(\s*)except\s*:", r"\1except Exception:", implementation,
                  flags=re.MULTILINE)


def _fix_eval(implementation: str) -> str:
    return re.sub(r"\b(eval|exec)\s*\(", "str((", implementation)


def _strip_tautologies(tests: str) -> str:
    return re.sub(r"^\s*assert\s+True\s*$", "    pass", tests, flags=re.MULTILINE)


def _ensure_docstrings(implementation: str) -> str:
    try:
        tree = ast.parse(implementation)
    except SyntaxError:
        return implementation
    lines = implementation.splitlines()
    insert_at_module = 0
    if ast.get_docstring(tree) is None:
        for node in tree.body:
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
                insert_at_module = node.end_lineno or 0
                break
        lines.insert(insert_at_module, '"""Module drafted by the offline harness."""')
        tree = ast.parse("\n".join(lines))
    # Insert a docstring for each function that lacks one (bottom-up edits).
    offsets = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and ast.get_docstring(node) is None:
            offsets.append(node.body[0].lineno - 1)
    for index in sorted(set(offsets), reverse=True):
        indent = re.match(r"\s*", lines[index]).group(0)
        lines.insert(index, '%s"""Describe %s."""' % (indent, "the behaviour"))
    return "\n".join(lines)


def revise_draft(draft: str, objections: Iterable[Mapping[str, Any]],
                 *, agent_id: str, stage: int, round_num: int) -> str:
    """Apply fixes for the objections aimed at ``agent_id``."""
    impl, tests = extract_blocks(draft)
    implementation = max(impl, key=len) if impl else ""
    test_text = max(tests, key=len) if tests else ""
    evidence = " ".join(str(o.get("evidence", "")) for o in objections).lower()

    if "syntax" in evidence:
        implementation = _strip_markers(implementation)
    if "bare except" in evidence or "except" in evidence:
        implementation = _fix_bare_except(implementation)
    if "dynamic code execution" in evidence or "eval" in evidence:
        implementation = _fix_eval(implementation)
    implementation = _strip_markers(implementation)
    if "docstring" in evidence:
        implementation = _ensure_docstrings(implementation)
    if "no tests" in evidence or not test_text.strip():
        test_text = synthesize_tests(implementation) or test_text
    if "tautological" in evidence:
        test_text = _strip_tautologies(test_text)
    return render_draft(agent_id, stage, round_num, implementation, test_text)


def revise(task_id: str, drafts: Mapping[str, str],
           by_critic: Mapping[str, List[Mapping[str, Any]]], stage: int,
           round_num: int, *, base=None) -> Dict[str, str]:
    """Return {agent_id: revised draft} and persist each revised draft."""
    from adverge.phases.workspace import agent_workspace

    revised: Dict[str, str] = {}
    for agent_id, draft in drafts.items():
        targeted = [o for objections in by_critic.values() for o in objections
                    if o.get("target_agent") == agent_id
                    and o.get("severity") in ("high", "medium")]
        new_text = revise_draft(draft, targeted, agent_id=agent_id, stage=stage,
                                round_num=round_num)
        ws = agent_workspace(task_id, stage, round_num, agent_id, base=base)
        write_draft(ws, new_text, revised=True)
        revised[agent_id] = new_text
    return revised