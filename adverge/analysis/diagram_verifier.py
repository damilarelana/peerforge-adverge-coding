"""Diagram verifier (Part 121, Part 135).

The check is structural, not aesthetic: an editorial diagram must be a
self-contained HTML/SVG file with no external references, the canonical palette,
and at least one label. A JSON architecture diagram must have unique node ids
and edges that reference existing nodes.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List

PALETTE = "#4DD0E1"
EXTERNAL = re.compile(r"""(?:src|href)\s*=\s*["'](https?://|//)""", re.IGNORECASE)
LABEL = re.compile(r">([^<>]{2,120})<")
MMD_START = re.compile(r"^\s*(flowchart|graph|sequenceDiagram|stateDiagram|classDiagram)",
                       re.MULTILINE)


def verify(path: Path | str) -> Dict[str, Any]:
    target = Path(path)
    try:
        text = target.read_text(encoding="utf-8")
    except OSError as exc:
        return {"path": str(target), "ok": False, "errors": ["unreadable: %s" % exc]}
    suffix = target.suffix.lower()
    errors: List[str] = []
    if suffix == ".json":
        errors.extend(_json(target, text))
    elif suffix in (".html", ".hh"):
        errors.extend(_html(text))
    elif suffix == ".mmd":
        errors.extend(_mermaid(text))
    elif suffix == ".txt":
        if not text.strip():
            errors.append("empty text diagram")
    else:
        errors.append("unsupported diagram suffix: %s" % suffix)
    return {"path": str(target), "ok": not errors, "errors": errors,
            "bytes": len(text.encode("utf-8"))}


def _json(path: Path, text: str) -> List[str]:
    errors = []
    try:
        payload = json.loads(text)
    except ValueError as exc:
        return ["invalid JSON: %s" % exc]
    nodes = payload.get("nodes")
    edges = payload.get("edges", [])
    if not isinstance(nodes, list) or not nodes:
        errors.append("nodes must be a non-empty list")
        return errors
    ids = []
    for node in nodes:
        if not isinstance(node, dict) or not node.get("id"):
            errors.append("node without id")
            continue
        ids.append(str(node["id"]))
    if len(ids) != len(set(ids)):
        errors.append("duplicate node ids")
    known = set(ids)
    for edge in edges:
        if not isinstance(edge, dict):
            errors.append("edge is not an object")
            continue
        source = str(edge.get("from", edge.get("source", "")))
        target = str(edge.get("to", edge.get("target", "")))
        if source not in known or target not in known:
            errors.append("edge references unknown node: %s -> %s"
                          % (source, target))
    return errors


def _html(text: str) -> List[str]:
    errors = []
    if "<svg" not in text and "<html" not in text.lower():
        errors.append("not an HTML/SVG document")
    if EXTERNAL.search(text):
        errors.append("external reference in a self-contained diagram")
    if PALETTE.lower() not in text.lower():
        errors.append("canonical palette %s is absent" % PALETTE)
    if not LABEL.search(text):
        errors.append("no text label")
    return errors


def _mermaid(text: str) -> List[str]:
    errors = []
    if not MMD_START.search(text):
        errors.append("not a mermaid diagram")
    if text.count("[") != text.count("]"):
        errors.append("unbalanced node brackets")
    return errors


def verify_all(directory: Path | str, *, limit: int = 500) -> Dict[str, Any]:
    root = Path(directory)
    if not root.is_dir():
        return {"ok": False, "checked": 0, "errors": ["not a directory: %s" % root]}
    files = sorted(path for path in root.rglob("*")
                   if path.is_file() and path.suffix in
                   (".json", ".html", ".mmd", ".txt"))[:limit]
    results = [verify(path) for path in files]
    failed = [row for row in results if not row["ok"]]
    return {"checked": len(results), "failed": len(failed),
            "ok": bool(results) and not failed, "results": results}