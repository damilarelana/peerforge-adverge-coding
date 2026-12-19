#!/usr/bin/env python3
"""scripts/continuity/cross_ref_auditor.py — v1.0

Audit every in-document Part reference against the Part headings that actually
exist. A specification that tells a builder "see Part N" when Part N is absent
is not self-contained; this auditor makes that failure loud.

Definitions
-----------
A reference is any of:
    Part 233        Parts 233      PART 233       §233        §233.2.2
    Part 165A       Part 963
A definition is a line matching:
    # PART 233: TITLE        # PART 165A — TITLE        ### PART 233 ...

Resolution sources, in order:
  1. a ``# PART`` heading in the spec;
  2. an entry in the in-document register delimited by
     ``<!-- PART-REFERENCE-REGISTER:START -->`` and
     ``<!-- PART-REFERENCE-REGISTER:END -->`` on the same line, which declares
     the reference as historical, foreign-spec, or intentionally absent.

Exit codes:
    0  every reference resolved (heading or register entry)
    1  at least one dangling reference
    2  the spec or the register is missing/unreadable

Usage:
    cross_ref_auditor.py [--spec PATH] [--json] [--strict]
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

_HERE = Path(__file__).resolve()
REPO = _HERE.parents[2]  # application root (development/code)
CHECKOUT = next((parent for parent in _HERE.parents
                 if (parent / "design").is_dir() and (parent / "development").is_dir()),
                REPO)
DEFAULT_SPEC = CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"

HEADING_RE = re.compile(r"^#{1,6}\s+PART\s+([0-9]+[A-Z]?)\b", re.I | re.M)
REF_RE = re.compile(r"\b(?:Parts?|PART|§)\s*([0-9]{1,4}[A-Z]?)(?:\.[0-9]+)*\b")
REGISTER_START = "<!-- PART-REFERENCE-REGISTER:START -->"
REGISTER_END = "<!-- PART-REFERENCE-REGISTER:END -->"
REGISTER_ROW = re.compile(
    r"^\|\s*(?:Part\s+)?([0-9]{1,4}[A-Z]?)\s*\|\s*(historical|foreign|absent|renumbered)\s*\|",
    re.I | re.M)


def definitions(text: str) -> set:
    return {m.group(1).upper() for m in HEADING_RE.finditer(text)}


def register(text: str) -> dict:
    start = text.find(REGISTER_START)
    end = text.find(REGISTER_END)
    if start == -1 or end == -1 or end < start:
        return {}
    block = text[start:end]
    return {m.group(1).upper(): m.group(2).lower()
            for m in REGISTER_ROW.finditer(block)}


def audit(text: str) -> dict:
    defined = definitions(text)
    registered = register(text)
    refs = Counter(m.group(1).upper() for m in REF_RE.finditer(text))
    dangling = sorted((r for r in refs if r not in defined and r not in registered),
                      key=lambda r: (-refs[r], r))
    return {
        "defined_parts": len(defined),
        "register_entries": len(registered),
        "referenced_parts": len(refs),
        "dangling": [{"part": r, "references": refs[r]} for r in dangling],
        "ok": not dangling,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Audit Part cross-references")
    ap.add_argument("--spec", default=str(DEFAULT_SPEC))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true",
                    help="also fail when the register is missing")
    args = ap.parse_args(argv)

    spec = Path(args.spec)
    if not spec.exists():
        print(f"ERROR: spec not found at {spec}", file=sys.stderr)
        return 2
    text = spec.read_text(encoding="utf-8", errors="ignore")
    report = audit(text)
    report["spec"] = str(spec)

    if args.strict and report["register_entries"] == 0:
        report["ok"] = False
        report["error"] = "PART-REFERENCE-REGISTER block missing"

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"defined Parts     : {report['defined_parts']}")
        print(f"register entries  : {report['register_entries']}")
        print(f"referenced Parts  : {report['referenced_parts']}")
        if report["dangling"]:
            print("DANGLING REFERENCES:")
            for row in report["dangling"]:
                print(f"  Part {row['part']}: {row['references']} reference(s)")
        else:
            print("all references resolved")
        if report.get("error"):
            print(f"ERROR: {report['error']}", file=sys.stderr)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
