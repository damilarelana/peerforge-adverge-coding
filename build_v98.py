#!/usr/bin/env python3
"""build_v98.py — release gate for the live specification.

The gate exists because the specification is the only artifact the downstream
builder receives. Everything else in this repository (the continuity scripts,
the FOUNDATIONS tree, the hooks) is scaffolding that improves the spec and is
invisible to that builder. A defect that survives into the spec is therefore a
defect in the product, and these gates are the machine-checkable subset of
"this text can be built from without guesswork".

Eight gates, all hard, first failure wins
-----------------------------------------
  G1  banner_version
        Line 1 declares `# PEERFORGE ADVERGE v<X.Y>` with X.Y == EXPECTED,
        claims self-containment, and every `see PART N` pointer on line 1
        resolves to a `# PART N` heading that actually exists.

  G2  part_heading_unique
        A `^# PART N` heading may appear more than once only when the Part is
        listed in the PART-DUPLICATE-REGISTER block with a disposition. This
        permits historical split documents to coexist without permitting an
        accidental paste.

  G3  invariant_declaration_unique
        An invariant may be *declared* more than once only inside a range that
        the INVARIANT-DUPLICATE-REGISTER block enumerates. Declaration sites
        are table rows `| **INV-N** |` and bullets `- INV-N:`; bare mentions
        are not declarations, so cross-references and supersession notes do not
        trip the gate.

  G4  placeholder_declared
        Outside code fences, `TODO` / `FIXME` / `TBD` / `PLACEHOLDER` may only
        appear on a line whose text contains a fragment registered in the
        PLACEHOLDER-CONTEXT-REGISTER block. The spec forbids undeclared
        placeholders, not the *word*: a rule that says "do not write TODO" and
        a registry row labelled `PLACEHOLDER:` are both correct text. The
        register is what distinguishes them from a real hole.

  G5  stub_registry
        `reports/STUB_REGISTER.csv` parses, has unique ids, required columns,
        and every recorded line is addressable in the spec and carries a stub
        marker. A registry that points at nothing is worse than no registry.

  G6  freeze1_fingerprint
        `FOUNDATIONS/freeze_list.yaml:fingerprints` maps Part number to the
        sha256 of that Part's body (heading up to, not including, the next
        `# PART` heading). A mismatch means a FREEZE-1 Part was edited.

  G7  archive_parity
        `design/specs/archive/peerforge-adverge-v9.9-spec.md` is byte-identical
        to the live spec. The archive is the published copy; drift between the
        two makes "which file did the builder read" unanswerable.

  G8  spec_digest
        `FOUNDATIONS/spec_digest.txt` equals the sha256 of the live spec. This
        is the continuity drift anchor (content digest, not mtime).

Usage
-----
    ./build_v98.py                    human-readable
    ./build_v98.py --json             machine-readable
    ./build_v98.py --allow-missing-foundations
                                      downgrade G6/G8 to warnings while the
                                      scaffolding tree is being (re)built

Exit codes
----------
    0  every gate passed (warnings allowed only with the flag above)
    1  a gate failed
    2  the spec itself is missing or unreadable
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent
SPEC = REPO / "design" / "specs" / "peerforge-adverge-v9.9-spec.md"
ARCHIVE = REPO / "design" / "specs" / "archive" / "peerforge-adverge-v9.9-spec.md"
FOUND = REPO / "FOUNDATIONS"
STUB_CSV = REPO / "reports" / "STUB_REGISTER.csv"

EXPECTED_VERSION = "9.9"
STUB_COLUMNS = ("id", "line", "owning_part", "kind", "behaviour")
STUB_MARKERS = re.compile(
    r"\bSTUB\b|NotImplementedError|\bTODO\b|\bpass\b|return \[\]|return \{\}")

BANNER_RE = re.compile(r"^#\s+PEERFORGE ADVERGE\s+v([0-9]+\.[0-9]+)\b")
PART_HEAD = re.compile(r"^# PART ([0-9]+[A-Z]?)\b", re.M)
PART_ANY = re.compile(r"^#{1,6}\s+PART\s+([0-9]+[A-Z]?)\b", re.M)
DECL_TABLE = re.compile(r"^\|\s*\*{0,2}(INV-[0-9]+)\*{0,2}\s*\|", re.M)
DECL_BULLET = re.compile(r"^[-*]\s+\*{0,2}(INV-[0-9]+)\*{0,2}\s*[:\u2014]", re.M)
PLACEHOLDER_TOKEN = re.compile(r"\b(TODO|FIXME|TBD|PLACEHOLDER)\b")
FENCE = re.compile(r"^\s*```", re.M)

REGISTER_BLOCKS = {
    "parts": "PART-DUPLICATE-REGISTER",
    "invariants": "INVARIANT-DUPLICATE-REGISTER",
    "placeholders": "PLACEHOLDER-CONTEXT-REGISTER",
}


class Failure(Exception):
    def __init__(self, gate: str, detail: str):
        super().__init__(detail)
        self.gate = gate
        self.detail = detail


# --------------------------------------------------------------------------
# register parsing
# --------------------------------------------------------------------------
def register_body(text: str, name: str) -> str:
    start = f"<!-- {name}:START -->"
    end = f"<!-- {name}:END -->"
    if start not in text:
        raise Failure(
            "registers",
            f"missing {start}; the gate cannot verify {name} without it")
    return text.split(start, 1)[1].split(end, 1)[0]


def register_rows(text: str, name: str) -> list:
    rows = []
    for line in register_body(text, name).splitlines():
        line = line.strip()
        if not line.startswith("|") or set(line) <= set("|-: "):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if not cells or cells[0].lower() in ("id", "part", "range", "fragment"):
            continue
        rows.append(cells)
    return rows


def _expand(token: str) -> list:
    token = token.strip().strip("`").upper()
    m = re.match(r"^INV-([0-9]+)\s*\.\.\s*(?:INV-)?([0-9]+)$", token)
    if m:
        lo, hi = int(m.group(1)), int(m.group(2))
        if lo > hi:
            raise Failure("registers", f"inverted invariant range {token!r}")
        return [f"INV-{n}" for n in range(lo, hi + 1)]
    return [token]


# --------------------------------------------------------------------------
# G1
# --------------------------------------------------------------------------
def gate_banner(text: str) -> dict:
    first = text.splitlines()[0] if text else ""
    m = BANNER_RE.match(first)
    if not m:
        raise Failure("G1", f"line 1 is not a PEERFORGE ADVERGE banner: {first[:90]!r}")
    version = m.group(1)
    if version != EXPECTED_VERSION:
        raise Failure(
            "G1", f"line 1 declares v{version} but this gate releases "
                  f"v{EXPECTED_VERSION}; a stale banner is a false version claim")
    if "SELF-CONTAINED" not in first.upper():
        raise Failure("G1", "line 1 does not claim self-containment")

    headings = {h.upper() for h in PART_ANY.findall(text)}
    pointers = re.findall(r"see PART\s+([0-9]+[A-Z]?)", first)
    dangling = [p for p in pointers if p.upper() not in headings]
    if dangling:
        raise Failure(
            "G1", "line 1 points at Part(s) that do not exist: "
                  + ", ".join(f"PART {p}" for p in dangling))
    return {"version": version, "line1_pointers": pointers}


# --------------------------------------------------------------------------
# G2
# --------------------------------------------------------------------------
def gate_parts(text: str) -> dict:
    counts = Counter(p.upper() for p in PART_HEAD.findall(text))
    dups = {p: n for p, n in counts.items() if n > 1}
    if not dups:
        return {"parts": len(counts), "duplicates": 0}
    registered = {}
    for cells in register_rows(text, REGISTER_BLOCKS["parts"]):
        try:
            registered[cells[0].strip().lstrip("#").replace("PART ", "").upper()] = cells
        except IndexError:
            raise Failure("registers", "PART-DUPLICATE-REGISTER row has no Part id")
    unregistered = sorted(set(dups) - set(registered))
    if unregistered:
        raise Failure(
            "G2", f"duplicate '# PART' heading(s) not registered: "
                  f"{', '.join('PART ' + p for p in unregistered)}")
    stale = sorted(set(registered) - set(dups))
    if stale:
        raise Failure(
            "G2", f"PART-DUPLICATE-REGISTER lists Part(s) that are not "
                  f"duplicated: {', '.join('PART ' + p for p in stale)}")
    return {"parts": len(counts), "duplicates": len(dups)}


# --------------------------------------------------------------------------
# G3
# --------------------------------------------------------------------------
def gate_invariants(text: str) -> dict:
    decl = Counter(DECL_TABLE.findall(text))
    decl.update(DECL_BULLET.findall(text))
    dups = {k: v for k, v in decl.items() if v > 1}
    allowed = set()
    for cells in register_rows(text, REGISTER_BLOCKS["invariants"]):
        allowed.update(_expand(cells[0]))
    unregistered = sorted(dups, key=lambda s: int(s.split("-")[1]))
    unregistered = [d for d in unregistered if d not in allowed]
    if unregistered:
        raise Failure(
            "G3", f"{len(unregistered)} invariant id(s) declared at multiple "
                  f"sites without a register entry: "
                  + ", ".join(unregistered[:10])
                  + ("" if len(unregistered) <= 10 else " ..."))
    stale = sorted(allowed - set(dups), key=lambda s: int(s.split("-")[1]))
    if stale:
        raise Failure(
            "G3", "INVARIANT-DUPLICATE-REGISTER claims duplicates that do not "
                  f"exist: {', '.join(stale[:10])}")
    return {"declaration_sites": sum(decl.values()),
            "distinct_invariants": len(decl),
            "duplicate_ids": len(dups)}


# --------------------------------------------------------------------------
# G4
# --------------------------------------------------------------------------
def outside_fence_lines(text: str):
    inside = False
    for lineno, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            inside = not inside
            continue
        if not inside:
            yield lineno, line
    if inside:
        raise Failure("G4", "unbalanced code fence: a ``` opener is never closed")


def gate_placeholders(text: str) -> dict:
    fragments = []
    for cells in register_rows(text, REGISTER_BLOCKS["placeholders"]):
        frag = cells[0].strip().strip("`")
        if not frag:
            raise Failure("registers", "PLACEHOLDER-CONTEXT-REGISTER row has no fragment")
        fragments.append(frag)

    offenders = []
    covered = Counter()
    total = 0
    for lineno, line in outside_fence_lines(text):
        if not PLACEHOLDER_TOKEN.search(line):
            continue
        total += 1
        hit = next((f for f in fragments if f in line), None)
        if hit is None:
            offenders.append((lineno, line.strip()[:120]))
        else:
            covered[hit] += 1
    if offenders:
        lineno, line = offenders[0]
        raise Failure(
            "G4", f"{len(offenders)} undeclared placeholder marker(s); first at "
                  f"line {lineno}: {line!r}")
    unused = [f for f in fragments if not covered[f]]
    if unused:
        raise Failure(
            "G4", f"PLACEHOLDER-CONTEXT-REGISTER fragment(s) match nothing: "
                  f"{', '.join(repr(u) for u in unused[:5])}")
    return {"sites": total, "fragments": len(fragments)}


# --------------------------------------------------------------------------
# G5
# --------------------------------------------------------------------------
def gate_stubs(text: str) -> dict:
    if not STUB_CSV.exists():
        raise Failure("G5", f"missing {STUB_CSV.relative_to(REPO)}")
    with STUB_CSV.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in STUB_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise Failure("G5", f"STUB_REGISTER.csv missing column(s): {missing}")
        rows = list(reader)
    if not rows:
        raise Failure("G5", "STUB_REGISTER.csv has no rows")

    spec_lines = text.splitlines()
    ids = Counter(r["id"] for r in rows)
    dup = [i for i, n in ids.items() if n > 1]
    if dup:
        raise Failure("G5", f"duplicate stub id(s): {', '.join(dup[:5])}")

    headings = {h.upper() for h in PART_ANY.findall(text)}
    for r in rows:
        if str(r.get("owning_part", "")).strip().upper() not in headings:
            raise Failure(
                "G5", f"{r['id']}: owning_part {r.get('owning_part')!r} has no "
                      f"'# PART' heading in the spec")
        try:
            line_no = int(r["line"])
        except (TypeError, ValueError):
            raise Failure("G5", f"{r['id']}: 'line' is not an integer")
        if not 1 <= line_no <= len(spec_lines):
            raise Failure(
                "G5", f"{r['id']}: recorded line {line_no} is not addressable "
                      f"(spec has {len(spec_lines)} lines)")
        if not STUB_MARKERS.search(spec_lines[line_no - 1]):
            raise Failure(
                "G5", f"{r['id']}: line {line_no} carries no stub marker; the "
                      f"registry has drifted from the spec: "
                      f"{spec_lines[line_no - 1].strip()[:100]!r}")
    return {"stubs": len(rows)}


# --------------------------------------------------------------------------
# G6
# --------------------------------------------------------------------------
def part_bodies(text: str) -> dict:
    heads = [(m.start(), m.group(1).upper()) for m in PART_HEAD.finditer(text)]
    bodies = {}
    for i, (pos, part) in enumerate(heads):
        end = heads[i + 1][0] if i + 1 < len(heads) else len(text)
        if part not in bodies:  # first heading wins; duplicates are G2's problem
            bodies[part] = text[pos:end]
    return bodies


def gate_freeze1(text: str, allow_missing: bool) -> dict:
    path = FOUND / "freeze_list.yaml"
    if not path.exists():
        if allow_missing:
            return {"status": "skipped", "reason": "freeze_list.yaml missing"}
        raise Failure("G6", f"missing {path.relative_to(REPO)}")
    import yaml
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    prints = doc.get("fingerprints")
    if not prints:
        if allow_missing:
            return {"status": "skipped", "reason": "no fingerprints block"}
        raise Failure("G6", "freeze_list.yaml declares no fingerprints block")
    bodies = part_bodies(text)
    for part, want in prints.items():
        key = str(part).upper().replace("PART ", "")
        if key not in bodies:
            raise Failure("G6", f"freeze_list.yaml fingerprints PART {key}, which "
                                "does not exist")
        got = hashlib.sha256(bodies[key].encode("utf-8")).hexdigest()
        if got != str(want):
            raise Failure(
                "G6", f"FREEZE-1 violation: PART {key} body hash is {got[:16]}... "
                      f"but freeze_list.yaml records {str(want)[:16]}...")
    return {"frozen_parts": len(prints)}


# --------------------------------------------------------------------------
# G7
# --------------------------------------------------------------------------
def gate_archive(spec_bytes: bytes) -> dict:
    if not ARCHIVE.exists():
        raise Failure("G7", f"missing archive copy {ARCHIVE.relative_to(REPO)}")
    other = ARCHIVE.read_bytes()
    if other != spec_bytes:
        raise Failure(
            "G7", f"archive copy differs from the live spec "
                  f"({len(other):,} B vs {len(spec_bytes):,} B); re-copy it")
    return {"archive_bytes": len(other)}


# --------------------------------------------------------------------------
# G8
# --------------------------------------------------------------------------
def gate_digest(spec_bytes: bytes, allow_missing: bool) -> dict:
    path = FOUND / "spec_digest.txt"
    if not path.exists():
        if allow_missing:
            return {"status": "skipped", "reason": "spec_digest.txt missing"}
        raise Failure("G8", f"missing {path.relative_to(REPO)}")
    want = path.read_text(encoding="utf-8").strip().split()[0]
    got = hashlib.sha256(spec_bytes).hexdigest()
    if want != got:
        raise Failure("G8", f"spec_digest.txt records {want[:16]}... but the spec "
                            f"hashes to {got[:16]}...")
    return {"digest": got}


# --------------------------------------------------------------------------
def audit(allow_missing: bool) -> dict:
    if not SPEC.exists():
        raise Failure("inputs", f"spec not found at {SPEC}")
    raw = SPEC.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        raise Failure("inputs", f"spec is not valid UTF-8: {e}")

    report = {"ok": True, "spec": str(SPEC), "bytes": len(raw)}
    report["banner"] = gate_banner(text)
    report["parts"] = gate_parts(text)
    report["invariants"] = gate_invariants(text)
    report["placeholders"] = gate_placeholders(text)
    report["stubs"] = gate_stubs(text)
    report["freeze1"] = gate_freeze1(text, allow_missing)
    report["archive"] = gate_archive(raw)
    report["digest"] = gate_digest(raw, allow_missing)
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="v9.9 release gate")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--allow-missing-foundations", action="store_true",
                    help="downgrade G6/G8 to warnings while scaffolding is rebuilt")
    args = ap.parse_args(argv)

    try:
        report = audit(args.allow_missing_foundations)
    except Failure as f:
        if args.json:
            print(json.dumps({"ok": False, "gate": f.gate, "error": f.detail},
                             indent=2))
        else:
            print(f"FAIL [{f.gate}]: {f.detail}", file=sys.stderr)
        return 2 if f.gate == "inputs" else 1

    if args.json:
        print(json.dumps(report, indent=2))
        return 0

    print(f"spec    : {report['bytes']:,} B, v{report['banner']['version']}")
    print(f"parts   : {report['parts']['parts']} headings, "
          f"{report['parts']['duplicates']} registered duplicate(s)")
    print(f"invars  : {report['invariants']['distinct_invariants']} distinct, "
          f"{report['invariants']['declaration_sites']} declaration sites, "
          f"{report['invariants']['duplicate_ids']} registered duplicate(s)")
    print(f"placeh. : {report['placeholders']['sites']} marker line(s), all "
          f"covered by {report['placeholders']['fragments']} fragment(s)")
    print(f"stubs   : {report['stubs']['stubs']} registry row(s) resolve")
    print(f"freeze1 : {report['freeze1']}")
    print(f"archive : {report['archive']['archive_bytes']:,} B identical")
    print(f"digest  : {report['digest']}")
    print("PASS: all v9.9 build gates green.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
