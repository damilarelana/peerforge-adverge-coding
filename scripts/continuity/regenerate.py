#!/usr/bin/env python3
"""
scripts/continuity/regenerate.py — Rebuild traceability and all six diagram styles.

Reads FOUNDATIONS/features/ and FOUNDATIONS/components/ (one file per item, or a
single aggregated file — both layouts are accepted), writes:

  FOUNDATIONS/traceability.json           bidirectional matrix + link confidence
  FOUNDATIONS/diagrams/features/<ID>.*    six styles per feature
  FOUNDATIONS/diagrams/components/<ID>.*  six styles per component

Six styles (Part 4, check 6): .mmd .txt .archify.json .editorial.html
.graphify.json .lieflat.html

Palette: FOUNDATIONS/palette.yaml. Both `palette:` and `colors:` top-level keys
are accepted, because the template in Part 4 wrote `palette:` while an earlier
draft of this script read `colors` — that mismatch made the script crash on the
shipped template.
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FOUND = REPO / "FOUNDATIONS"
DIAGRAMS = FOUND / "diagrams"

SIX_STYLES = (".mmd", ".txt", ".archify.json", ".editorial.html",
              ".graphify.json", ".lieflat.html")


def _load_yaml(path):
    import yaml
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _iter_items(subdir):
    out = []
    d = FOUND / subdir
    if not d.exists():
        return out
    for p in sorted(d.glob("*.yaml")):
        doc = _load_yaml(p)
        if not isinstance(doc, dict):
            continue
        if "id" in doc:
            out.append(doc)
            continue
        for key in ("features", "components"):
            for entry in doc.get(key) or []:
                if isinstance(entry, dict) and "id" in entry:
                    out.append(entry)
    return out


def _palette():
    path = FOUND / "palette.yaml"
    if not path.exists():
        return "#4DD0E1", "#FFB74D"
    raw = _load_yaml(path)
    root = raw.get("colors") or raw.get("palette") or raw
    primary = str(root.get("primary") or "#4DD0E1")
    accent = str(root.get("accent") or root.get("secondary") or "#FFB74D")
    return primary, accent


PRIMARY, ACCENT = _palette()
BG = "#1A1A2E"
FG = "#F8F8F2"


def write_mermaid(item_id, name, edges, out):
    lines = ["flowchart TB", f'  N["{item_id}<br/>{name}"]:::focal']
    for i, (rel, target) in enumerate(edges):
        lines.append(f'  T{i}["{target}"]:::other')
        lines.append(f'  N -->|{rel}| T{i}')
    lines.append(f"  classDef focal fill:{BG},stroke:{PRIMARY},"
                 f"stroke-width:2px,color:{FG};")
    lines.append(f"  classDef other fill:{BG},stroke:{ACCENT},"
                 f"stroke-width:2px,color:{FG};")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_ascii(item_id, name, edges, out):
    w = 78
    top = "┌" + "─" * (w - 2) + "┐"
    bot = "└" + "─" * (w - 2) + "┘"
    lines = [top, "│ " + (f"{item_id}: {name}"[:w - 2]).ljust(w - 2) + "│",
             "├" + "─" * (w - 2) + "┤"]
    if not edges:
        lines.append("│ " + "(no outgoing edges)".ljust(w - 2) + "│")
    for rel, target in edges:
        lines.append("│ " + (f"  {rel} → {target}"[:w - 2]).ljust(w - 2) + "│")
    lines.append(bot)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _graph(item_id, name, edges):
    nodes = {item_id: {"id": item_id, "label": name, "type": "item"}}
    ed = []
    for rel, target in edges:
        nodes.setdefault(target, {"id": target, "label": target, "type": "other"})
        ed.append({"source": item_id, "target": target, "label": rel})
    return list(nodes.values()), ed


def write_archify(item_id, name, edges, out):
    nodes, ed = _graph(item_id, name, edges)
    out.write_text(json.dumps({
        "schema_version": "2.0",
        "diagram_type": "architecture",
        "meta": {"title": f"{item_id}: {name}", "theme": "dark",
                 "palette": {"primary": PRIMARY, "accent": ACCENT}},
        "nodes": nodes, "edges": ed,
    }, indent=2) + "\n", encoding="utf-8")


def write_editorial(item_id, name, edges, out):
    rows = "".join(f"<li>{rel} → {t}</li>" for rel, t in edges)
    out.write_text(
        f'<!DOCTYPE html><html><head><meta charset="utf-8">'
        f"<title>{item_id}</title>"
        f"<style>body{{background:{BG};color:{FG};font-family:Inter,sans-serif}}"
        f"h1{{color:{PRIMARY}}}</style></head><body>"
        f"<h1>{item_id}: {name}</h1><ul>{rows}</ul></body></html>\n",
        encoding="utf-8")


def write_graphify(item_id, name, edges, out):
    nodes, ed = _graph(item_id, name, edges)
    out.write_text(json.dumps({
        "meta": {"title": f"{item_id}: {name}", "palette": {
            "primary": PRIMARY, "accent": ACCENT}},
        "nodes": nodes, "edges": ed,
    }, indent=2) + "\n", encoding="utf-8")


def write_lieflat(item_id, name, edges, out):
    rows = "".join(f"<tr><td>{rel}</td><td>{t}</td></tr>" for rel, t in edges)
    out.write_text(
        f'<!DOCTYPE html><html><head><meta charset="utf-8">'
        f"<title>{item_id}</title>"
        f"<style>body{{background:{BG};color:{FG};font-family:Inter,sans-serif}}"
        f"h1{{color:{PRIMARY}}}</style></head><body>"
        f"<h1>{item_id}: {name}</h1>"
        f"<table border=\"1\"><tr><th>Relation</th><th>Target</th></tr>"
        f"{rows}</table></body></html>\n",
        encoding="utf-8")


WRITERS = {
    ".mmd": write_mermaid,
    ".txt": write_ascii,
    ".archify.json": write_archify,
    ".editorial.html": write_editorial,
    ".graphify.json": write_graphify,
    ".lieflat.html": write_lieflat,
}


def emit(item_id, name, edges, subdir):
    d = DIAGRAMS / subdir
    d.mkdir(parents=True, exist_ok=True)
    for style in SIX_STYLES:
        WRITERS[style](item_id, name, edges, d / f"{item_id}{style}")


def main() -> int:
    features = _iter_items("features")
    components = _iter_items("components")
    if not features and not components:
        print("ERROR: no features or components in FOUNDATIONS/; "
              "run bootstrap.sh first", file=sys.stderr)
        return 1

    feat_ids = [str(f["id"]) for f in features]
    comp_ids = [str(c["id"]) for c in components]

    unknown = []
    ftc, ctf, confidence = {}, {}, {}

    for f in features:
        fid = str(f["id"])
        comps = [str(c) for c in (f.get("enabled_components") or [])]
        ftc[fid] = comps
        for cid in comps:
            if cid not in comp_ids:
                unknown.append(f"{fid} -> {cid}")
            confidence[f"{fid}->{cid}"] = 1.0 if cid in comp_ids else 0.0

    for c in components:
        cid = str(c["id"])
        feats = [str(x) for x in (c.get("enables_features") or [])]
        ctf[cid] = feats
        for fid in feats:
            if fid not in feat_ids:
                unknown.append(f"{cid} -> {fid}")
            confidence[f"{cid}->{fid}"] = 1.0 if fid in feat_ids else 0.0

    (FOUND / "traceability.json").write_text(json.dumps({
        "matrix": {"feature_to_components": ftc, "component_to_features": ctf},
        "confidence": confidence,
    }, indent=2) + "\n", encoding="utf-8")

    for f in features:
        fid = str(f["id"])
        edges = [("enabled_by", str(c)) for c in (f.get("enabled_components") or [])]
        edges += [("protected_by", str(i)) for i in (f.get("invariants") or [])]
        edges += [("rationale", str(j)) for j in (f.get("complexity_rationale_ids") or [])]
        emit(fid, str(f.get("name") or f.get("title") or ""), edges, "features")

    for c in components:
        cid = str(c["id"])
        edges = [("depends_on", str(d)) for d in (c.get("dependencies") or [])]
        edges += [("enables", str(x)) for x in (c.get("enables_features") or [])]
        edges += [("protected_by", str(i)) for i in (c.get("invariants") or [])]
        edges += [("rationale", str(j)) for j in (c.get("complexity_rationale_ids") or [])]
        emit(cid, str(c.get("name") or c.get("title") or ""), edges, "components")

    print(f"Regenerated traceability and {len(features) + len(components)} × "
          f"{len(SIX_STYLES)} diagrams "
          f"({len(features)} features, {len(components)} components).")
    if unknown:
        print("DANGLING LINKS:", file=sys.stderr)
        for u in unknown:
            print(f"  {u}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
