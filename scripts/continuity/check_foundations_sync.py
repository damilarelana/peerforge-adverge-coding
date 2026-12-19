#!/usr/bin/env python3
"""scripts/continuity/check_foundations_sync.py — v1.0

FOUNDATIONS <-> specification drift audit (Part 302.4, "Validator check 19").

The claim under test
--------------------
Every `FOUNDATIONS/features/*.yaml` and `FOUNDATIONS/components/*.yaml` maps to a
Part **and** an invariant block that actually exists in the specification, and
every Part the scope file claims to cover is reached by at least one such
mapping. A traceability graph that points at a Part nobody wrote is worth less
than no graph at all, because it reads as coverage.

What is checked (all hard; first failure wins, like the validator)
-----------------------------------------------------------------
  1. every YAML parses and carries the required keys;
  2. item IDs are unique across features and components;
  3. each `spec_ref.part` names a `# PART N` heading present in the spec;
  4. each `spec_ref.section`, when given, appears in the spec;
  5. each declared `invariants[]` ID appears literally in the spec;
  6. every part in `scope.yaml:in_scope_parts` is claimed by >= 1 item
     (unless the part is listed in `scope.yaml:covered_by_other_surface`);
  7. no item claims a part that `scope.yaml` declares out of scope;
  8. each item has all six diagram styles under `FOUNDATIONS/diagrams/`;
  9. `scope.yaml` declared counts match the tree (features, components,
     invariants, stubs).

Deliberately *not* checked here: whether the YAML content is a good
description. That is a review question, not a machine question, and pretending
otherwise is how "PASS" files get written.

Usage:
    check_foundations_sync.py             human-readable
    check_foundations_sync.py --json      machine-readable
    check_foundations_sync.py --spec PATH override the spec path

Exit codes:
    0  in sync
    1  drift found (message names the item, the field, and the expectation)
    2  cannot determine: FOUNDATIONS or the spec is missing/unreadable, OR the
       traceability layer is not initialised (no scope.yaml, or an item without
       spec_ref/invariants). Exit 2 is NOT a pass and NOT drift: there is
       nothing yet to be in sync with. See FOUNDATIONS/STATUS.md.
"""
import argparse
import json
import re
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
REPO = _HERE.parents[2]  # application root (development/code)
CHECKOUT = next((parent for parent in _HERE.parents
                 if (parent / "design").is_dir() and (parent / "development").is_dir()),
                REPO)
FOUND = REPO / "FOUNDATIONS"
DEFAULT_SPEC = CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"

SIX_STYLES = (".mmd", ".txt", ".archify.json", ".editorial.html",
              ".graphify.json", ".lieflat.html")

PART_HEADING_RE = re.compile(r"^#{1,6}\s+PART\s+([0-9]+[A-Z]?)\b", re.I | re.M)

REQUIRED_ITEM_KEYS = ("id", "title", "spec_ref", "invariants")


class Drift(Exception):
    """A named, specific disagreement between the tree and the spec."""


class NotInitialised(Exception):
    """The tree does not yet declare what it is meant to cover.

    Distinct from Drift: Drift is "these two disagree"; this is "there is no
    scope to agree with". Reported as exit 2 (cannot determine), never as a
    pass, so a missing scope cannot be mistaken for coverage.
    """


def prerequisites() -> list:
    """Reasons the audit cannot decide, checked before any comparison."""
    reasons = []
    scope_path = FOUND / "scope.yaml"
    if not scope_path.exists():
        reasons.append(f"{scope_path.relative_to(REPO)} is missing")
    for kind in ("features", "components"):
        for p in sorted((FOUND / kind).glob("*.yaml")):
            try:
                doc = _yaml(p)
            except Drift as e:
                reasons.append(str(e))
                continue
            if not isinstance(doc, dict):
                continue
            missing = [k for k in REQUIRED_ITEM_KEYS if k not in doc]
            if missing:
                reasons.append(f"{kind}/{p.name} declares no {', '.join(missing)}")
    return reasons


def _yaml(path: Path):
    import yaml
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:  # a malformed file is drift, not a crash
        raise Drift(f"{path.name}: not valid YAML: {e}")


def _items(kind: str):
    files = sorted((FOUND / kind).glob("*.yaml"))
    out = []
    for p in files:
        doc = _yaml(p)
        if not isinstance(doc, dict):
            raise Drift(f"{kind}/{p.name}: top level must be a mapping")
        missing = [k for k in REQUIRED_ITEM_KEYS if k not in doc]
        if missing:
            raise Drift(f"{kind}/{p.name}: missing required key(s) {missing}")
        out.append((p, doc))
    return out


def _part_headings(spec_text: str) -> set:
    return {m.group(1).upper() for m in PART_HEADING_RE.finditer(spec_text)}


def _part_of(item: dict) -> str:
    ref = item.get("spec_ref")
    if isinstance(ref, dict):
        part = ref.get("part")
    else:
        part = ref
    if part is None:
        raise Drift(f"{item.get('id')}: spec_ref has no 'part'")
    return str(part).strip().upper().lstrip("#").replace("PART ", "")


def _section_of(item: dict) -> str:
    ref = item.get("spec_ref")
    return (ref.get("section") or "").strip() if isinstance(ref, dict) else ""


def audit(spec_text: str) -> dict:
    headings = _part_headings(spec_text)
    features = _items("features")
    components = _items("components")

    if not features:
        raise Drift("FOUNDATIONS/features/ contains no *.yaml")
    if not components:
        raise Drift("FOUNDATIONS/components/ contains no *.yaml")

    # 2. unique ids
    seen = {}
    for kind, rows in (("feature", features), ("component", components)):
        for path, doc in rows:
            iid = str(doc["id"])
            if iid in seen:
                raise Drift(f"duplicate item id {iid!r} "
                            f"({seen[iid]} and {kind}/{path.name})")
            seen[iid] = f"{kind}/{path.name}"

    parts_used = {}
    for kind, rows in (("feature", features), ("component", components)):
        for path, doc in rows:
            iid = doc["id"]
            # 3. Part exists
            part = _part_of(doc)
            if part not in headings:
                raise Drift(
                    f"{kind} {iid} ({path.name}) references PART {part}, "
                    "which has no '# PART' heading in the spec")
            parts_used.setdefault(part, []).append(iid)

            # 4. section exists
            section = _section_of(doc)
            if section and section not in spec_text:
                raise Drift(
                    f"{kind} {iid} ({path.name}) references section "
                    f"{section!r}, which does not appear in the spec")

            # 5. invariants present
            invs = doc.get("invariants") or []
            if not isinstance(invs, list) or not invs:
                raise Drift(f"{kind} {iid} ({path.name}) declares no invariants")
            for inv in invs:
                token = str(inv).strip()
                if not re.match(r"^INV-[0-9]+$", token):
                    raise Drift(
                        f"{kind} {iid} ({path.name}) invariant {token!r} is not "
                        "of the form INV-<number>")
                if token not in spec_text:
                    raise Drift(
                        f"{kind} {iid} ({path.name}) declares {token}, which "
                        "does not appear in the spec")

            # 8. six diagrams
            for style in SIX_STYLES:
                hits = [c for c in (FOUND / "diagrams").rglob(f"{iid}{style}")
                        if c.is_file()]
                if not hits:
                    raise Drift(f"{kind} {iid}: missing diagram {iid}{style}")
                if any(c.stat().st_size == 0 for c in hits):
                    raise Drift(f"{kind} {iid}: empty diagram {iid}{style}")

    # 6/7 + 9. scope agreement
    scope_path = FOUND / "scope.yaml"
    if not scope_path.exists():
        raise Drift("FOUNDATIONS/scope.yaml missing")
    scope = _yaml(scope_path)
    in_scope = [str(p).upper() for p in (scope.get("in_scope_parts") or [])]
    out_scope = [str(p).upper() for p in (scope.get("out_of_scope_parts") or [])]
    covered_elsewhere = {str(p).upper()
                         for p in (scope.get("covered_by_other_surface") or [])}
    if not in_scope:
        raise Drift("scope.yaml declares no in_scope_parts")

    for part in out_scope:
        if part in parts_used:
            raise Drift(f"PART {part} is out of scope in scope.yaml but "
                        f"claimed by {parts_used[part]}")
    unclaimed = [p for p in in_scope
                 if p not in parts_used and p not in covered_elsewhere]
    if unclaimed:
        raise Drift("in-scope Parts with no FOUNDATIONS item: "
                    + ", ".join(unclaimed))

    declared = scope.get("counts") or {}
    actual = {
        "features": len(features),
        "components": len(components),
        "invariants": sum(len(d["invariants"]) for _, d in features + components),
        "stubs": len((_yaml(FOUND / "stubs.yaml").get("stubs") or [])
                     if (FOUND / "stubs.yaml").exists() else []),
    }
    for key, value in actual.items():
        want = declared.get(key)
        if want is None:
            raise Drift(f"scope.yaml counts.{key} is not declared")
        if int(want) != int(value):
            raise Drift(f"scope.yaml counts.{key}={want} but the tree has {value}")

    return {
        "ok": True,
        "parts_defined_in_spec": len(headings),
        "features": actual["features"],
        "components": actual["components"],
        "invariants": actual["invariants"],
        "stubs": actual["stubs"],
        "parts_claimed": len(parts_used),
        "in_scope_parts": len(in_scope),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="FOUNDATIONS <-> spec sync audit")
    ap.add_argument("--spec", default=str(DEFAULT_SPEC))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    spec_path = Path(args.spec)
    if not FOUND.is_dir():
        print(f"ERROR: FOUNDATIONS missing at {FOUND}", file=sys.stderr)
        return 2
    if not spec_path.exists():
        print(f"ERROR: spec not found at {spec_path}", file=sys.stderr)
        return 2

    reasons = prerequisites()
    if reasons:
        if args.json:
            print(json.dumps({"ok": False, "status": "not_initialised",
                              "reasons": reasons}, indent=2))
        else:
            print("NOT INITIALISED (exit 2, cannot determine):", file=sys.stderr)
            for r in reasons:
                print(f"  - {r}", file=sys.stderr)
            print("  See FOUNDATIONS/STATUS.md. Do not invent a scope to make "
                  "this pass.", file=sys.stderr)
        return 2

    try:
        report = audit(spec_path.read_text(encoding="utf-8", errors="ignore"))
    except Drift as e:
        if args.json:
            print(json.dumps({"ok": False, "error": str(e)}, indent=2))
        else:
            print(f"DRIFT: {e}", file=sys.stderr)
        return 1

    report["spec"] = str(spec_path)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"features   : {report['features']}")
        print(f"components : {report['components']}")
        print(f"invariants : {report['invariants']}")
        print(f"stubs      : {report['stubs']}")
        print(f"Parts      : {report['parts_claimed']} claimed of "
              f"{report['in_scope_parts']} in scope "
              f"({report['parts_defined_in_spec']} defined in spec)")
        print("FOUNDATIONS and spec are in sync.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
