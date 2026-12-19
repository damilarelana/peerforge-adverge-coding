"""Property-based canary (Part 3.7.2, PROP-1..4).

A deterministic, seeded sample of the input space. PROP-1: no LLM, no external
oracle. PROP-2: the same seed produces the same cases. PROP-3: the predicate is
supplied by the caller; the canary does not invent correctness. PROP-4: when a
draft cannot be exercised (no callable, non-Python), the result is a skip, not
a pass that claims coverage.

A failing case is shrunk by one step: integers move toward zero, strings lose
their last character. That is enough to make the report readable without
importing a shrinker framework.
"""
from __future__ import annotations

import ast
import json
import os
import random
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

DEFAULT_SEED = 42
DEFAULT_EXAMPLES = 50
MAX_STRING = 200
MAX_CALLABLES = 8
MAX_PROBE_EXAMPLES = 100
MAX_PROBE_SECONDS = 30
MAX_PROBE_ARGS = 6


@dataclass
class PropertyResult:
    status: str                      # passed | failed | skipped
    examples: int = 0
    failures: List[Dict[str, Any]] = field(default_factory=list)
    seed: int = DEFAULT_SEED
    reason: str = ""
    callables: List[str] = field(default_factory=list)
    timeout_seconds: int = 0
    duration_ms: int = 0

    @property
    def passed(self) -> bool:
        return self.status == "passed"

    def as_dict(self) -> Dict[str, Any]:
        return {"status": self.status, "examples": self.examples,
                "failures": self.failures, "seed": self.seed,
                "reason": self.reason, "callables": self.callables,
                "timeout_seconds": self.timeout_seconds,
                "duration_ms": self.duration_ms}


def _edge_values(kind: str) -> List[Any]:
    kind = (kind or "").lower()
    if kind in ("int", "integer"):
        return [0, 1, -1, 2, 10, 10 ** 6]
    if kind in ("float", "number"):
        return [0.0, 1.0, -1.0, 0.5, 1e-9, 1e9]
    if kind in ("str", "string"):
        return ["", "a", " ", "üñï", "x" * MAX_STRING]
    if kind in ("bool", "boolean"):
        return [True, False]
    if kind in ("list", "array"):
        return [[], [0], [1, -1], list(range(10))]
    return [None, 0, ""]


def sample_cases(schema: Mapping[str, str], *, seed: int = DEFAULT_SEED,
                 examples: int = DEFAULT_EXAMPLES) -> List[Dict[str, Any]]:
    """Deterministic cases: the edge values first, then seeded random values."""
    if examples < 1:
        raise ValueError("examples must be >= 1")
    rng = random.Random(seed)
    names = sorted(schema)
    if not names:
        return [{}]
    cases: List[Dict[str, Any]] = []
    edge_count = max(len(_edge_values(schema[name])) for name in names)
    for index in range(min(examples, edge_count)):
        case = {}
        for name in names:
            values = _edge_values(schema[name])
            case[name] = values[index % len(values)]
        cases.append(case)
    while len(cases) < examples:
        case = {}
        for name in names:
            kind = (schema[name] or "").lower()
            if kind in ("int", "integer"):
                case[name] = rng.randint(-50, 50)
            elif kind in ("float", "number"):
                case[name] = round(rng.uniform(-50, 50), 4)
            elif kind in ("str", "string"):
                case[name] = "".join(rng.choice("abc XYZ09ü") for _ in range(rng.randint(0, 12)))
            elif kind in ("bool", "boolean"):
                case[name] = rng.choice([True, False])
            elif kind in ("list", "array"):
                case[name] = [rng.randint(-9, 9) for _ in range(rng.randint(0, 5))]
            else:
                case[name] = rng.choice([None, 0, ""])
        cases.append(case)
    return cases


def check(function: Optional[Callable[..., Any]], schema: Mapping[str, str], *,
          predicate: Optional[Callable[[Any], bool]] = None,
          seed: int = DEFAULT_SEED, examples: int = DEFAULT_EXAMPLES
          ) -> PropertyResult:
    """Run the seeded cases. A non-callable is a skip (PROP-4), never a pass."""
    if not callable(function):
        return PropertyResult("skipped", 0, [], seed)
    failures: List[Dict[str, Any]] = []
    for case in sample_cases(schema, seed=seed, examples=examples):
        try:
            value = function(**case)
        except Exception as exc:
            failures.append(_failure(case, "%s: %s" % (type(exc).__name__, exc)))
            continue
        if predicate is not None:
            try:
                ok = bool(predicate(value))
            except Exception as exc:
                failures.append(_failure(case, "predicate raised %s" % type(exc).__name__))
                continue
            if not ok:
                failures.append(_failure(case, "predicate returned false"))
        if failures:
            return PropertyResult("failed", examples, [failures[0]], seed)
    return PropertyResult("passed", examples, [], seed)


def _failure(case: Dict[str, Any], reason: str) -> Dict[str, Any]:
    return {"case": case, "reason": reason, "shrunk": shrink_case(case)}


def shrink_case(case: Dict[str, Any]) -> Dict[str, Any]:
    """One shrinking step: integers toward 0, strings lose their last char."""
    out = dict(case)
    for name, value in out.items():
        if isinstance(value, bool):
            continue
        if isinstance(value, int):
            out[name] = value // 2
        elif isinstance(value, str) and value:
            out[name] = value[:-1]
    return out


# ------------------------------------------------------- declared callables
_NAME_KINDS = {
    "n": "int", "i": "int", "j": "int", "k": "int", "a": "int", "b": "int",
    "x": "int", "y": "int", "num": "int", "count": "int", "index": "int",
    "size": "int", "limit": "int", "value": "int", "total": "int",
    "s": "str", "text": "str", "name": "str", "label": "str", "path": "str",
    "key": "str", "word": "str", "message": "str",
    "flag": "bool", "enabled": "bool", "ok": "bool",
    "items": "list", "values": "list", "rows": "list", "data": "list",
    "p": "float", "rate": "float", "ratio": "float", "price": "float",
}
_ANNOTATION_KINDS = {
    "int": "int", "float": "float", "str": "str", "bool": "bool",
    "list": "list", "sequence": "list", "tuple": "list", "set": "list",
}
_PROBE_CHILD = r"""
import importlib.util, json, sys
payload = json.load(sys.stdin)
failures = []
for spec in payload["callables"]:
    try:
        module = importlib.import_module(spec["module"])
        function = getattr(module, spec["name"])
    except Exception as exc:
        failures.append({"callable": spec["name"], "case": {},
                         "reason": "import failed: %s: %s" % (type(exc).__name__, exc)})
        continue
    for index, case in enumerate(spec["cases"]):
        args = case.get("args", [])
        kwargs = case.get("kwargs", {})
        try:
            first = function(*args, **kwargs)
            second = function(*args, **kwargs)
        except Exception as exc:
            failures.append({"callable": spec["name"], "index": index,
                             "args": args, "kwargs": kwargs,
                             "reason": "%s: %s" % (type(exc).__name__, exc)})
            break
        try:
            equal = bool(first == second)
        except Exception:
            equal = False
        if not equal:
            failures.append({"callable": spec["name"], "index": index,
                             "args": args, "kwargs": kwargs,
                             "reason": "non-deterministic result for the same input"})
            break
print(json.dumps({"failures": failures}))
"""


def _annotation_kind(node: Optional[ast.expr]) -> Optional[str]:
    if node is None:
        return None
    try:
        text = ast.unparse(node).lower()
    except Exception:  # pragma: no cover - older ast fallback
        return None
    for token, kind in _ANNOTATION_KINDS.items():
        if token in text:
            return kind
    return None


def _schema_for(node: ast.FunctionDef) -> Optional[Dict[str, str]]:
    args = list(getattr(node.args, "posonlyargs", [])) + list(node.args.args)
    args += list(node.args.kwonlyargs)
    if node.args.vararg is not None or node.args.kwarg is not None:
        return None
    args = [arg for arg in args if arg.arg not in ("self", "cls")]
    if len(args) > MAX_PROBE_ARGS:
        return None
    schema: Dict[str, str] = {}
    for arg in args:
        kind = _annotation_kind(arg.annotation) or _NAME_KINDS.get(arg.arg.lower()) or "int"
        schema[arg.arg] = kind
    return schema


def declared_callables(workspace: Path,
                       sources: Optional[Sequence[Any]] = None
                       ) -> List[Dict[str, Any]]:
    """Public top-level callables declared by the draft's Python sources.

    Only names, arity and simple annotations/name-based argument kinds are
    read (PROP-3): no semantic quality judgment is made here.
    """
    root = Path(workspace).resolve()
    if sources is None:
        candidates = [Path("src/main.py")]
    else:
        candidates = [Path(item) for item in sources]
    found: List[Dict[str, Any]] = []
    seen: set[str] = set()
    for relative in candidates:
        path = (root / relative).resolve() if not relative.is_absolute() else relative.resolve()
        try:
            path.relative_to(root)
        except ValueError:
            continue
        if not path.is_file() or path.suffix.lower() != ".py":
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError):
            continue
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            if node.name.startswith("_") or node.name in seen:
                continue
            schema = _schema_for(node)
            if schema is None:
                continue
            seen.add(node.name)
            relative_module = path.relative_to(root).with_suffix("")
            module_name = ".".join(relative_module.parts)
            found.append({
                "name": node.name,
                "module": module_name,
                "path": str(path),
                "schema": schema,
                "params": list(schema),
                "positional": [arg.arg for arg in
                               (list(getattr(node.args, "posonlyargs", []))
                                + list(node.args.args))
                               if arg.arg not in ("self", "cls")],
            })
            if len(found) >= MAX_CALLABLES:
                return found
    return found


def run_workspace(workspace: Path | str,
                  sources: Optional[Sequence[Any]] = None,
                  *, seed: int = DEFAULT_SEED, examples: int = DEFAULT_EXAMPLES,
                  timeout_seconds: int = MAX_PROBE_SECONDS
                  ) -> PropertyResult:
    """Run a bounded, seeded determinism/crash probe over declared callables.

    Cases come from :func:`sample_cases`.  The probe executes in a child
    process with a hard wall-clock timeout so a draft cannot stall the verifier;
    no declared callable, or a non-Python workspace, returns ``skipped`` with a
    reason — never a green pass without evaluation.
    """
    root = Path(workspace)
    started = time.monotonic()
    limit = max(1, min(int(examples or DEFAULT_EXAMPLES), MAX_PROBE_EXAMPLES))
    timeout = max(1, min(int(timeout_seconds or MAX_PROBE_SECONDS),
                         MAX_PROBE_SECONDS))
    callables = declared_callables(root, sources)
    names = [spec["name"] for spec in callables]
    if not callables:
        return PropertyResult("skipped", 0, [], int(seed),
                              reason="no_declared_callables",
                              callables=[], timeout_seconds=timeout,
                              duration_ms=int((time.monotonic() - started) * 1000))
    payload: List[Dict[str, Any]] = []
    for spec in callables:
        cases = sample_cases(spec["schema"], seed=int(seed), examples=limit)
        positional = [name for name in spec["positional"]]
        keyword_only = [name for name in spec["params"] if name not in positional]
        rendered = []
        for case in cases:
            rendered.append({
                "args": [case[name] for name in positional],
                "kwargs": {name: case[name] for name in keyword_only},
            })
        payload.append({k: spec[k] for k in ("name", "module", "path")}
                       | {"cases": rendered})
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = str(root) + os.pathsep + env.get("PYTHONPATH", "")
    kwargs: Dict[str, Any] = {}
    if hasattr(os, "name") and os.name == "posix":
        def _limits():
            try:
                import resource
                cap = 512 * 1024 * 1024
                resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
            except Exception:
                pass
        kwargs["preexec_fn"] = _limits
    try:
        proc = subprocess.run(
            [sys.executable, "-c", _PROBE_CHILD],
            cwd=str(root), input=json.dumps({"callables": payload}),
            capture_output=True, text=True, timeout=timeout, env=env, **kwargs)
    except subprocess.TimeoutExpired:
        return PropertyResult("failed", 0, [{
            "callable": names[0], "case": {}, "reason": "timeout"}],
            int(seed), reason="timeout", callables=names,
            timeout_seconds=timeout,
            duration_ms=int((time.monotonic() - started) * 1000))
    except OSError as exc:
        return PropertyResult("failed", 0, [{
            "callable": names[0], "case": {}, "reason": "spawn_error: %s" % exc}],
            int(seed), reason="spawn_error", callables=names,
            timeout_seconds=timeout,
            duration_ms=int((time.monotonic() - started) * 1000))
    duration = int((time.monotonic() - started) * 1000)
    if proc.returncode != 0:
        return PropertyResult("failed", 0, [{
            "callable": names[0], "case": {},
            "reason": "probe exited %s: %s" % (proc.returncode,
                                                (proc.stderr or "").strip()[:200])}],
            int(seed), reason="probe_error", callables=names,
            timeout_seconds=timeout, duration_ms=duration)
    try:
        report = json.loads(proc.stdout.strip().splitlines()[-1])
        failures = list(report.get("failures") or [])
    except (ValueError, IndexError, TypeError) as exc:
        return PropertyResult("failed", 0, [{
            "callable": names[0], "case": {},
            "reason": "probe output unreadable: %s" % exc}],
            int(seed), reason="probe_error", callables=names,
            timeout_seconds=timeout, duration_ms=duration)
    if failures:
        first = dict(failures[0])
        case = dict(first.get("case") or {})
        if "args" in first:
            case = {"args": first.get("args"), "kwargs": first.get("kwargs", {})}
        return PropertyResult(
            "failed", len(payload and payload[0].get("cases") or []),
            [{"callable": first.get("callable", ""), "case": case,
              "reason": str(first.get("reason") or "failed")}],
            int(seed), reason="", callables=names,
            timeout_seconds=timeout, duration_ms=duration)
    return PropertyResult(
        "passed", limit, [], int(seed), reason="", callables=names,
        timeout_seconds=timeout, duration_ms=duration)


def run(function, schema, **kwargs) -> Dict[str, Any]:
    return check(function, schema, **kwargs).as_dict()
