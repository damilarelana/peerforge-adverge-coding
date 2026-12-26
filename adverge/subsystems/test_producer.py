"""Test skeleton production (Part 38).

Generates pytest skeletons from function signatures: one happy-path test and one
parameter-shape test per public function. The skeletons assert only what the
signature guarantees; they mark where the author must state the expected value,
so generated tests do not masquerade as coverage.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Any, Dict, List

SKIP = {"self", "cls"}


@dataclass(frozen=True)
class Skeleton:
    name: str
    source: str

    def as_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "source": self.source}


def _params(node: ast.FunctionDef) -> List[str]:
    args = [arg.arg for arg in node.args.args if arg.arg not in SKIP]
    args += [arg.arg for arg in node.args.kwonlyargs]
    return args


def produce(source: str, *, module: str = "target") -> Dict[str, Any]:
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return {"ok": False, "skeletons": [], "error": "line %s: %s" % (exc.lineno, exc.msg)}
    functions = [node for node in tree.body
                 if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                 and not node.name.startswith("_")]
    skeletons: List[Skeleton] = []
    for node in functions:
        params = _params(node)
        calls = ", ".join("%s=..." % name for name in params)
        body = [
            "def test_%s_returns():" % node.name,
            "    # TODO: state the expected value before this counts as a test.",
            "    result = %s.%s(%s)" % (module, node.name, calls),
            "    assert result is not None",
            "",
            "def test_%s_parameters():" % node.name,
            "    import inspect",
            "    signature = inspect.signature(%s.%s)" % (module, node.name),
            "    assert list(signature.parameters) == %r" % (params,),
            "",
        ]
        skeletons.append(Skeleton("test_%s" % node.name, "\n".join(body)))
    header = "# Generated skeletons: fill in the TODOs; they are not coverage yet.\n\n"
    return {"ok": True, "skeletons": [skeleton.as_dict() for skeleton in skeletons],
            "count": len(skeletons), "error": "",
            "source": header + "\n".join(skeleton.source for skeleton in skeletons)}
