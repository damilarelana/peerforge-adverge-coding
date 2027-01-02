"""Canary injection (CAN-1..3, Part 3.7).

A canary is a test that a *correct* draft must fail: it asserts a false value
about a public function. If pytest passes with the canaries present, the draft
is too weak (it accepted a false claim) and ``canary_all_failed`` is False.

The canary file is always removed by ``cleanup`` — including on error — so a
later round never inherits stale canaries (CAN-3).
"""
from __future__ import annotations

import ast
import contextlib
import random
from pathlib import Path
from typing import Dict, Iterator, List

CANARY_FILE = "tests/test__canary_generated.py"
_SAMPLE_ARGS = {
    "": [],
    "text": ["''"], "s": ["''"], "name": ["'x'"], "value": ["0"],
    "a": ["0"], "b": ["0"], "x": ["0"], "y": ["0"], "n": ["0"],
    "items": ["[]"], "data": ["[]"], "path": ["'/tmp/x'"],
    "argv": ["[]"], "args": ["()"],
}


def public_functions(source_py: Path) -> List[str]:
    try:
        tree = ast.parse(Path(source_py).read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return []
    return [node.name for node in tree.body
            if isinstance(node, ast.FunctionDef) and not node.name.startswith("_")]


def _args_for(fn: ast.AST) -> List[str]:
    params = fn.args.args if isinstance(fn, ast.FunctionDef) else []
    out: List[str] = []
    for arg in params:
        if arg.arg in ("self", "cls"):
            continue
        out.append(_SAMPLE_ARGS.get(arg.arg, ["0"])[0])
    return out


def build_canaries(source_py: Path, *,
                   seed: int = 42) -> Dict[str, object]:
    """Return a canary test module body that must fail against a correct draft."""
    source_py = Path(source_py)
    functions = public_functions(source_py)
    tree = ast.parse(source_py.read_text(encoding="utf-8")) if source_py.exists() else None
    defs = {node.name: node for node in (tree.body if tree else [])
            if isinstance(node, ast.FunctionDef)}
    lines = ["# Generated canary: a correct implementation must FAIL these."]
    if not functions:
        lines += ["def test_canary_reflexive_false():", "    assert 1 == 2"]
        return {"body": "\n".join(lines) + "\n", "functions": []}
    rng = random.Random(seed)
    for name in functions[:3]:
        args = ", ".join(_args_for(defs[name]))
        wrong = rng.choice(["'__canary_impossible__'", "-987654321", "None"])
        lines += [
            "def test_canary_%s(): " % name,
            "    from src.main import %s" % name,
            "    assert %s(%s) == %s" % (name, args, wrong),
        ]
    return {"body": "\n".join(lines) + "\n", "functions": functions}


@contextlib.contextmanager
def injected(workdir: Path, source_py: Path, *, seed: int = 42) -> Iterator[Dict[str, object]]:
    """Inject canaries for the duration of the block; always clean up."""
    workdir = Path(workdir)
    canary = workdir / CANARY_FILE
    canary.parent.mkdir(parents=True, exist_ok=True)
    payload = build_canaries(source_py, seed=seed)
    canary.write_text(str(payload["body"]), encoding="utf-8")
    try:
        yield payload
    finally:
        cleanup(workdir)


def cleanup(workdir: Path) -> None:
    for path in (Path(workdir) / CANARY_FILE,
                 Path(workdir) / "tests" / "__pycache__"):
        if path.is_dir():
            for child in path.iterdir():
                child.unlink(missing_ok=True)
            path.rmdir()
        else:
            path.unlink(missing_ok=True)


def evaluate(workdir: Path, source_py: Path, *, seed: int = 42,
             timeout: int = 120) -> Dict[str, object]:
    """Inject, run pytest, and report whether all canaries failed (as required)."""
    from adverge.subsystems.test_runner import run_pytest

    with injected(workdir, source_py, seed=seed):
        result = run_pytest(workdir, timeout=timeout)
    return {
        "canary_all_failed": result["exit"] not in (0, 5),
        "canary_exit": result["exit"],
        "canary_output": result["output"][-1000:],
    }