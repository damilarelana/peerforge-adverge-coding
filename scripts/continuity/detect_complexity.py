#!/usr/bin/env python3
"""
scripts/continuity/detect_complexity.py — Complexity lint + stale-justification gate.

This is a LINTER, not a generator. It never writes a justification. A
justification is an argument backed by evidence (an invariant, a Part, a
benchmark, an upstream bug); a script cannot invent one, and a file full of
`PLACEHOLDER — fill in` rows is worse than no file, because it makes the
coverage gate look satisfied while proving nothing.

Two jobs:

1. DENSITY REPORT (informational). Counts structural signals that usually
   indicate load-bearing complexity and reports how many have a matching
   justification. Coverage is a hint, not a proof.

2. STALE-EVIDENCE GATE (--strict, fail-closed). Every `do_not_remove`
   justification asserts "this exact code is load-bearing". If its
   `looks_like` text no longer appears anywhere in the specification, the
   evidence has rotted: either the code moved (update `spec_location`) or the
   code is gone (retire the justification through the six-step ritual). A
   justification whose evidence cannot be located is not protection, it is a
   claim that can no longer be checked.

Usage:
    detect_complexity.py            human-readable report, exit 0
    detect_complexity.py --json     machine-readable report, exit 0
    detect_complexity.py --strict   exit 1 if any do_not_remove evidence is stale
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
SPEC = CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"
FOUND = REPO / "FOUNDATIONS"
JUST = FOUND / "justifications.jsonl"

SIGNALS = (
    ("hard_ceiling", re.compile(
        r"\b(max_rounds|max_concurrent|max_agents|max_queue|MAX_QUEUE_DEPTH|"
        r"hard ceiling|hard cap|round ceiling)\b", re.I)),
    ("duplicated_check", re.compile(
        r"\b(duplicated|twice|both call sites|same check in two places)\b", re.I)),
    ("deliberate_guard", re.compile(
        r"\b(intentionally (?:returns?|skips?|rejects?|refuses?)|by design|"
        r"deliberately (?:ignored|skipped|rejected|omitted)|fail-closed)\b", re.I)),
)


def _justifications():
    if not JUST.exists():
        return []
    out = []
    for line in JUST.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out


def _covered(sig_text: str, line_no: int, justs) -> str:
    for j in justs:
        loc = str(j.get("spec_location") or "")
        if re.search(rf"\b{line_no}\b", loc):
            return str(j.get("justification_id") or "?")
        looks = str(j.get("looks_like") or "")
        if looks and looks in sig_text:
            return str(j.get("justification_id") or "?")
    return ""


def scan(text: str, justs) -> list:
    findings = []
    for kind, pat in SIGNALS:
        for m in pat.finditer(text):
            line_no = text.count("\n", 0, m.start()) + 1
            snippet = m.group(0).strip()[:120]
            findings.append({
                "kind": kind,
                "line": line_no,
                "text": snippet,
                "covered_by": _covered(snippet, line_no, justs),
            })
    return findings


def stale_justifications(text: str, justs) -> list:
    stale = []
    for j in justs:
        if not j.get("do_not_remove"):
            continue
        looks = str(j.get("looks_like") or "").strip()
        loc = str(j.get("spec_location") or "").strip()
        if looks and looks in text:
            continue
        m = re.search(r"\bline (\d{1,6})\b", loc)
        if m:
            lo = int(m.group(1))
            lines = text.splitlines()
            if 1 <= lo <= len(lines) and looks and looks in lines[lo - 1]:
                continue
        stale.append({
            "justification_id": j.get("justification_id"),
            "spec_location": loc,
            "looks_like": looks[:120],
            "reason": ("no `looks_like` text to search for"
                       if not looks else "`looks_like` text not found in spec"),
        })
    return stale


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Complexity lint (read-only)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true",
                    help="fail if any do_not_remove justification is stale")
    args = ap.parse_args(argv)

    if not SPEC.exists():
        print(f"ERROR: spec missing at {SPEC}", file=sys.stderr)
        return 2

    text = SPEC.read_text(encoding="utf-8")
    justs = _justifications()
    findings = scan(text, justs)
    stale = stale_justifications(text, justs)
    uncovered = [f for f in findings if not f["covered_by"]]
    by_kind = {}
    for f in findings:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1

    report = {
        "spec": str(SPEC.relative_to(CHECKOUT)),
        "justifications": len(justs),
        "do_not_remove": sum(1 for j in justs if j.get("do_not_remove")),
        "stale_justifications": len(stale),
        "stale_details": stale,
        "signals": len(findings),
        "uncovered_signals": len(uncovered),
        "by_kind": by_kind,
        "uncovered_sample": uncovered[:25],
        "note": ("Density coverage is a hint, not proof. The fail-closed "
                 "signal is `stale_justifications`: a do_not_remove "
                 "justification whose cited evidence no longer exists."),
    }

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("COMPLEXITY LINT")
        print("=" * 60)
        print(f"spec                : {report['spec']}")
        print(f"justifications      : {len(justs)} "
              f"({report['do_not_remove']} do_not_remove)")
        print(f"stale justifications: {len(stale)}")
        print(f"signals             : {len(findings)} "
              f"({len(uncovered)} without a matching justification)")
        for kind in sorted(by_kind):
            print(f"  {kind:18s} {by_kind[kind]:5d}")
        if stale:
            print("\nSTALE (fail-closed under --strict):")
            for s in stale:
                print(f"  {s['justification_id']}: {s['reason']} "
                      f"({s['spec_location']!r})")
        if uncovered:
            print("\nUncovered signals (first 10, informational):")
            for f in uncovered[:10]:
                print(f"  L{f['line']:6d} {f['kind']:18s} {f['text']}")
            print("Add a justification only when you can argue it from "
                  "evidence. This tool will not write one for you.")

    if args.strict and stale:
        print(f"\nFAIL: {len(stale)} stale do_not_remove justification(s).",
              file=sys.stderr)
        return 1
    if args.strict:
        print(f"\nOK: {report['do_not_remove']} do_not_remove justification(s) "
              "still cite text that exists.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
