"""Archify bridge (Part 120/121).

PeerForge supplies the evidence and the palette; Archify renders it. The bridge
builds a self-contained document (no external references), validates its
structure before writing, and refuses to emit a diagram whose edges point at
nodes that do not exist.
"""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping

PALETTE = {"primary": "#4DD0E1", "secondary": "#FFB74D", "accent": "#BD93F9",
           "background": "#1A1A2E", "text": "#F8F8F2"}


class ArchifyError(ValueError):
    """The diagram document is structurally invalid."""


def build(nodes: Iterable[Mapping[str, Any]], edges: Iterable[Mapping[str, Any]],
          *, title: str, kind: str = "architecture") -> Dict[str, Any]:
    node_rows = []
    ids = set()
    for node in nodes:
        node_id = str(node.get("id", "")).strip()
        if not node_id:
            raise ArchifyError("node without id")
        if node_id in ids:
            raise ArchifyError("duplicate node id: %s" % node_id)
        ids.add(node_id)
        node_rows.append({"id": node_id,
                          "label": str(node.get("label", node_id))[:80],
                          "type": str(node.get("type", "component"))})
    if not node_rows:
        raise ArchifyError("a diagram needs at least one node")
    edge_rows = []
    for edge in edges:
        source = str(edge.get("from", edge.get("source", "")))
        target = str(edge.get("to", edge.get("target", "")))
        if source not in ids or target not in ids:
            raise ArchifyError("edge references unknown node: %s -> %s"
                               % (source, target))
        edge_rows.append({"from": source, "to": target,
                          "label": str(edge.get("label", ""))[:60]})
    return {"type": kind, "title": title, "theme": "dark",
            "palette": dict(PALETTE), "nodes": node_rows, "edges": edge_rows}


def to_html(document: Mapping[str, Any]) -> str:
    """Render a minimal self-contained SVG diagram with labels and palette."""
    nodes = list(document.get("nodes", []))
    edges = list(document.get("edges", []))
    by_id = {node["id"]: node for node in nodes}
    width = max(320, 220 * min(len(nodes), 4))
    height = 120 + 60 * max(1, len(nodes) // 4)
    parts = ['<!doctype html><html><head><meta charset="utf-8"><title>%s</title>'
             '</head><body style="background:%s;color:%s">'
             % (html.escape(str(document.get("title", "diagram"))),
                PALETTE["background"], PALETTE["text"]),
             '<svg width="%d" height="%d" role="img" aria-label="%s">'
             % (width, height, html.escape(str(document.get("title", "diagram"))))]
    positions = {}
    for index, node in enumerate(nodes):
        x = 20 + (index % 4) * 220
        y = 20 + (index // 4) * 60
        positions[node["id"]] = (x, y)
    for edge in edges:
        source = positions.get(edge["from"])
        target = positions.get(edge["to"])
        if not source or not target:
            continue
        parts.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" '
                     'stroke-width="1"/>' % (source[0] + 40, source[1] + 12,
                                             target[0], target[1] + 12,
                                             PALETTE["secondary"]))
    for node in nodes:
        x, y = positions[node["id"]]
        colour = PALETTE["primary"] if node.get("type") == "feature" else PALETTE["accent"]
        parts.append('<rect x="%d" y="%d" width="160" height="24" rx="4" fill="%s"/>'
                     % (x, y, PALETTE["background"]))
        parts.append('<text x="%d" y="%d" fill="%s" font-size="12">%s</text>'
                     % (x + 6, y + 16, colour, html.escape(str(node["label"]))))
    parts.append("</svg></body></html>")
    return "".join(parts)


def write(document: Mapping[str, Any], path: Path | str) -> Path:
    from adverge.analysis.diagram_verifier import verify

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.suffix == ".html":
        target.write_text(to_html(document), encoding="utf-8")
    else:
        target.write_text(json.dumps(dict(document), indent=2), encoding="utf-8")
    report = verify(target)
    if not report["ok"]:
        raise ArchifyError("written diagram failed verification: %s"
                           % report["errors"])
    return target