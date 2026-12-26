"""Graph to Mermaid (Part 216, Part 227).

Emits a Mermaid flowchart from nodes and edges. Identifiers are sanitised to a
safe alphabet and labels are quoted, so a node named ``x"] --> evil`` cannot
break out of the diagram syntax.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Tuple

SAFE = re.compile(r"[^A-Za-z0-9_-]")


def ident(name: str) -> str:
    cleaned = SAFE.sub("_", str(name)).strip("_")
    return cleaned or "node"


def mermaid(nodes: Iterable[Tuple[str, str]], edges: Iterable[Tuple[str, str]],
            *, direction: str = "LR") -> str:
    if direction not in ("LR", "TD", "TB", "RL", "BT"):
        raise ValueError("unsupported direction: %s" % direction)
    lines = ["flowchart %s" % direction]
    for node_id, label in nodes:
        safe = ident(node_id)
        text = str(label).replace('"', "'").replace("\n", " ")
        lines.append('  %s["%s"]' % (safe, text))
    for source, target in edges:
        lines.append("  %s --> %s" % (ident(source), ident(target)))
    return "\n".join(lines) + "\n"


def validate(text: str) -> Dict[str, Any]:
    lines = [line for line in text.splitlines() if line.strip()]
    problems: List[str] = []
    if not lines or not lines[0].startswith("flowchart "):
        problems.append("missing flowchart header")
    for line in lines[1:]:
        if "-->" not in line and not line.strip().endswith("]"):
            problems.append("unrecognised line: %s" % line[:60])
    return {"lines": len(lines), "ok": not problems, "problems": problems}
