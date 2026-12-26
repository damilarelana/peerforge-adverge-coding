#!/usr/bin/env python3
"""
scripts/continuity/preflight.py — Print the touch-list for an improvement plan.

Reads the plan, reads FOUNDATIONS/, prints exactly which features, components,
invariants and STUBs the plan would affect.

Fail-closed rule (Part 4, step 3 of the six-step ritual): if the plan names a
manifest ID that does not exist in FOUNDATIONS/, preflight exits non-zero. A
plan that references a phantom feature cannot be preflighted, because there is
nothing to protect.

Usage:
    preflight.py <plan.md>            human-readable touch-list
    preflight.py <plan.md> --json     machine-readable touch-list
"""
import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FOUND = REPO / "FOUNDATIONS"

ID_RE = re.compile(r"\b(FEAT|COMP|STUB|INV|JUS|ADR|CHG|REM)-[A-Z0-9][A-Z0-9-]*\b")
INV_NUM_RE = re.compile(r"\bINV-(\d{1,5})\b")


def _load_yaml(path):
    import yaml
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _iter_items(subdir):
    """Yield one dict per feature/component.

    Supports both layouts:
      * one file per item  (FOUNDATIONS/features/FEAT-X.yaml)
      * one aggregated file (FOUNDATIONS/features/features.yaml)
    """
    out = []
    for p in sorted((FOUND / subdir).glob("*.yaml")):
        doc = _load_yaml(p)
        if not isinstance(doc, dict):
            continue
        if "id" in doc:
            out.append((p, doc))
            continue
        for key in ("features", "components"):
            for entry in doc.get(key) or []:
                if isinstance(entry, dict) and "id" in entry:
                    out.append((p, entry))
    return out


def _stub_list():
    doc = _load_yaml(FOUND / "stubs.yaml") if (FOUND / "stubs.yaml").exists() else {}
    stubs = doc.get("stubs", []) if isinstance(doc, dict) else []
    if isinstance(stubs, str):          # tolerate the legacy one-line form
        return []
    return [s for s in stubs if isinstance(s, dict)]


def _invariant_ids():
    if not (FOUND / "invariants.yaml").exists():
        return set()
    doc = _load_yaml(FOUND / "invariants.yaml")
    ids = set()
    for entry in doc.get("invariants", []) or []:
        if isinstance(entry, dict) and "id" in entry:
            ids.add(str(entry["id"]))
    return ids


def collect(plan_text: str) -> dict:
    plan = plan_text.lower()
    features = [(p, f) for p, f in _iter_items("features")
                if str(f["id"]).lower() in plan
                or str(f.get("name", "")).lower() in plan]
    components = [(p, c) for p, c in _iter_items("components")
                  if str(c["id"]).lower() in plan
                  or str(c.get("name", "")).lower() in plan]
    stubs = [s for s in _stub_list()
             if str(s.get("id", "")).lower() in plan
             or str(s.get("name", "")).lower() in plan]

    refs = {m.group(0) for m in ID_RE.finditer(plan_text)}

    known = ({str(f["id"]) for _, f in _iter_items("features")}
             | {str(c["id"]) for _, c in _iter_items("components")}
             | {str(s.get("id")) for s in _stub_list()}
             | _invariant_ids())
    unknown = sorted(r for r in refs if r.startswith(("FEAT-", "COMP-", "STUB-")) and r not in known)

    inv_numbers = {int(m.group(1)) for m in INV_NUM_RE.finditer(plan_text)}
    return {
        "features": [f for _, f in features],
        "components": [c for _, c in components],
        "stubs": stubs,
        "referenced_ids": sorted(refs),
        "unknown_ids": unknown,
        "invariants_referenced": sorted(inv_numbers),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Continuity preflight (touch-list)")
    ap.add_argument("plan")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    plan_path = Path(args.plan)
    if not plan_path.exists():
        print(f"ERROR: no plan at {plan_path}", file=sys.stderr)
        return 2
    if not (FOUND / "features").exists():
        print("ERROR: FOUNDATIONS/features missing; run bootstrap.sh first",
              file=sys.stderr)
        return 1

    report = collect(plan_path.read_text(encoding="utf-8"))
    report["plan"] = str(plan_path)
    report["ok"] = not report["unknown_ids"]

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("TOUCH-LIST")
        print("=" * 60)
        print(f"Features ({len(report['features'])}):")
        for f in report["features"]:
            print(f"  {f['id']}: {f.get('name', '')}")
        print(f"Components ({len(report['components'])}):")
        for c in report["components"]:
            print(f"  {c['id']}: {c.get('name', '')}")
        print(f"Stubs ({len(report['stubs'])}):")
        for s in report["stubs"]:
            print(f"  {s['id']}: {s.get('name', '')}")
        print(f"Invariants referenced ({len(report['invariants_referenced'])}):")
        for n in report["invariants_referenced"]:
            print(f"  INV-{n}")
        if report["unknown_ids"]:
            print("\nUNKNOWN IDS (not in FOUNDATIONS):", file=sys.stderr)
            for i in report["unknown_ids"]:
                print(f"  {i}", file=sys.stderr)
            print("\nDeclare new items in FOUNDATIONS/pending/ first.",
                  file=sys.stderr)
        elif not (report["features"] or report["components"] or report["stubs"]):
            print("\nNo manifest entries matched. If this is a new feature, "
                  "declare it in FOUNDATIONS/pending/ first.")

    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
