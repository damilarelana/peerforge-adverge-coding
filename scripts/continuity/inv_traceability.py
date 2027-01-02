#!/usr/bin/env python3
"""inv_traceability.py — build the invariant -> test traceability table (W2).

For every INV definition row in the specification, decide whether a conformance test
is attached and, if so, how. The classification is evidence-based and conservative:

  named        a T-… id appears in the definition row itself
  cited        the id appears in a test-table row elsewhere (a row that carries a T- id)
  by_range     the owning Part declares a test range (e.g. "T-RE-01..T-RE-30") and the
               invariant's Part is the same, so the range covers it
  part_section   the owning Part has a Tests/Conformance heading and at least one T- id
                 (the tests exist, the link to this id is by section rather than by name)
  untested     the owning Part carries no test id and no test section at all

Nothing is inferred across Parts: an invariant is only credited to a test in its own
Part, because cross-Part credit is how a traceability table becomes fiction.

Writes FOUNDATIONS/inv_traceability.csv and prints a summary.
"""
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

_HERE = Path(__file__).resolve()
ROOT = _HERE.parents[2]  # application root (development/code)
CHECKOUT = next((parent for parent in _HERE.parents
                 if (parent / "design").is_dir() and (parent / "development").is_dir()),
                ROOT)
_DEFAULT_SPEC = CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"
_argv_spec = None
for _i, _a in enumerate(sys.argv[1:]):
    if _a == "--spec" and _i + 2 <= len(sys.argv[1:]):
        _argv_spec = sys.argv[_i + 2]
    elif _a.startswith("--spec="):
        _argv_spec = _a.split("=", 1)[1]
SPEC = Path(_argv_spec) if _argv_spec else _DEFAULT_SPEC
OUT = ROOT / "FOUNDATIONS" / "inv_traceability.csv"

DEF_ROW = re.compile(r"^\|\s*(INV-\d+[A-Z-]*)\s*\|(.*)$")
PART_H = re.compile(r"^# PART (\d+)([A-Z]?)\b")
TEST_ID = re.compile(r"\bT-[A-Z0-9]+-\d+\b")
TEST_RANGE = re.compile(r"\bT-[A-Z0-9]+-\d+\s*(?:\.\.|–|-)\s*T?-?[A-Z0-9]*-\d+\b")


def main():
    lines = SPEC.read_text(encoding="utf-8").splitlines()

    # owning Part for every line
    owner = {}
    current = None
    for i, line in enumerate(lines, 1):
        m = PART_H.match(line)
        if m:
            current = m.group(1) + m.group(2)
        owner[i] = current

    # per-Part evidence
    part_tests = defaultdict(list)          # part -> [line]
    part_ranges = defaultdict(list)         # part -> [line]
    part_test_section = set()               # parts that declare a Tests/Conformance heading
    for i, line in enumerate(lines, 1):
        p = owner.get(i)
        if p is None:
            continue
        # tests are written as tables in most Parts and as bullet lists in others,
        # so credit any line, not just table rows
        if TEST_ID.search(line):
            part_tests[p].append(i)
        if TEST_RANGE.search(line):
            part_ranges[p].append(i)
        if re.match(r"^#{2,4}\s", line) and re.search(r"test|conformance|verif", line, re.I):
            part_test_section.add(p)

    # test rows that mention an INV id ("cited")
    cited = defaultdict(set)                # inv id -> {parts}
    for i, line in enumerate(lines, 1):
        if DEF_ROW.match(line):
            continue
        if TEST_ID.search(line):
            for m in re.finditer(r"\bINV-\d+[A-Z-]*\b", line):
                cited[m.group(0)].add(owner.get(i))

    rows = []
    for i, line in enumerate(lines, 1):
        m = DEF_ROW.match(line)
        if not m:
            continue
        inv_id, rest = m.group(1), m.group(2)
        part = owner.get(i)
        if TEST_ID.search(rest):
            verdict, evidence = "named", f"line {i}"
        elif part in cited.get(inv_id, set()):
            verdict, evidence = "cited", f"test row in Part {part}"
        elif part_ranges.get(part):
            verdict, evidence = "by_range", f"Part {part} declares {TEST_RANGE.search(lines[part_ranges[part][0]-1]).group(0) or 'a test range'}"
        elif part in part_test_section and part_tests.get(part):
            verdict, evidence = "part_section", f"Part {part}: test section + {len(part_tests[part])} test ids, linked by section"
        elif part_tests.get(part):
            verdict, evidence = "part_has_tests", f"Part {part}: {len(part_tests[part])} test ids, none covering this id"
        else:
            verdict, evidence = "untested", f"Part {part}: no test id and no test section"
        # level: named/cited/by_range are id-level traceability; "part" means the
        # evidence is the owning Part's own test ids, which is a declared level
        level = "part" if verdict in ("part_section", "part_has_tests") else verdict
        part_test_ids = " ".join(sorted({TEST_ID.search(lines[n - 1]).group(0) for n in part_tests.get(part, [])}))[:200]
        rows.append({"inv": inv_id, "part": part, "line": i, "verdict": verdict,
                     "level": level, "part_tests": part_test_ids,
                     "evidence": evidence, "statement": rest.strip()[:120]})

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["inv", "part", "line", "verdict", "level", "part_tests", "evidence", "statement"])
        w.writeheader()
        w.writerows(rows)

    counts = Counter(r["verdict"] for r in rows)
    print(f"rows={len(rows)} -> {OUT.relative_to(ROOT)}")
    for k in ("named", "cited", "by_range", "part_section", "part_has_tests", "untested"):
        print(f"  {k:<15} {counts.get(k, 0)}")
    hard = [r for r in rows if r["verdict"] == "untested"]
    print(f"  untested Parts: {sorted({r['part'] for r in hard}, key=lambda x: int(re.sub(r'\D','',x) or 0))[:12]}")
    levels = Counter(r["level"] for r in rows)
    print(f"  levels: " + ", ".join(f"{k}={v}" for k, v in sorted(levels.items())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
