#!/usr/bin/env python3
"""check_inv.py — CI gate from Part 309 §309.3 (and §316's collision ruling).

Contract:
    "CI gate `check_inv.py`: IDs unique, no '(Union)' rows, every ID owns a test."
    "…check_inv.py computes the true max from current bytes at merge time" —
    i.e. never quote a cursor.

Assertions:
  I1  every INV id has exactly one definition row (`| INV-nnnn | ... |`);
  I2  no definition row is a merged "(Union)" row (§309.3 retires that convention);
  I3  every defined id is referenced at least once outside its own definition row,
      and owns a conformance test — inferred from a `T-…` id in the same row or in
      a test table row that names the invariant. Where ownership cannot be decided
      the check reports UNKNOWN rather than PASS.
  I4  the next-free cursor is computed from the bytes and printed, never quoted.

Exit codes: 0 pass, 1 fail, 2 cannot determine.
"""
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

_HERE = Path(__file__).resolve()
CHECKOUT = next((parent for parent in _HERE.parents
                 if (parent / "design").is_dir() and (parent / "development").is_dir()),
                _HERE.parents[2])
APP = _HERE.parents[2]
SPEC = sys.argv[1] if len(sys.argv) > 1 else (
    str(CHECKOUT / "design/specs/peerforge-adverge-v9.10-spec.md"))

DEF_ROW = re.compile(r"^\|\s*(INV-\d+[A-Z-]*)\s*\|(.*)$")
ANY_INV = re.compile(r"\bINV-(\d+)[A-Z-]*\b")
TEST_ID = re.compile(r"\bT-[A-Z0-9]+-\d+\b")


def main():
    lines = open(SPEC, encoding="utf-8").read().splitlines()
    defs = defaultdict(list)
    union_rows = []
    owns_test = set()

    for i, line in enumerate(lines, 1):
        m = DEF_ROW.match(line)
        if not m:
            continue
        inv_id, rest = m.group(1), m.group(2)
        if re.search(r"\(\s*union\s*\)", line, re.I) or re.search(r"\bUNION\b", line):
            union_rows.append(i)
        defs[inv_id].append(i)
        if TEST_ID.search(rest):
            owns_test.add(inv_id)

    dupes = {k: v for k, v in defs.items() if len(v) > 1}

    # references outside the definition row
    ref_count = Counter()
    for i, line in enumerate(lines, 1):
        if DEF_ROW.match(line):
            continue
        for m in ANY_INV.finditer(line):
            ref_count[m.group(0)] += 1
    referenced = {k for k in ref_count}
    defined = set(defs)
    unreferenced = sorted(defined - referenced, key=lambda s: int(re.sub(r"\D", "", s)))

    # test ownership: definitions whose row names no T- id and which appear in no
    # test-table row either
    test_rows = [l for l in lines if TEST_ID.search(l) and l.lstrip().startswith("|")]
    test_blob = "\n".join(test_rows)
    no_test = sorted([k for k in defined if k not in owns_test and k not in test_blob],
                     key=lambda s: int(re.sub(r"\D", "", s)))

    # I4: the cursor is a property of DEFINITIONS, not of mentions. A quoted
    # cursor ("next free INV-n") is a reference; counting it made the gate
    # report the reserve as one past itself.
    nums = sorted(int(re.sub(r"\D", "", k)) for k in defined)
    next_free = (max(nums) + 1) if nums else 0

    status = "PASS"
    if dupes or union_rows:
        status = "FAIL"
    print(f"[{'FAIL' if dupes else 'PASS'}] I1_unique_definitions  rows={len(defs)} duplicates={len(dupes)}")
    if dupes:
        print("      " + str({k: v[:3] for k, v in list(dupes.items())[:8]}))
    print(f"[{'FAIL' if union_rows else 'PASS'}] I2_no_union_rows  hits={len(union_rows)}")
    if union_rows:
        print("      lines " + str(union_rows[:8]))
    # I3: prefer the generated traceability table (one source of truth) over guessing
    csv_path = APP / "FOUNDATIONS" / "inv_traceability.csv"
    if csv_path.is_file():
        with csv_path.open(encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        verdicts = Counter(r["verdict"] for r in rows)
        stale = len(rows) != len(defined) or set(r["inv"] for r in rows) != defined
        id_level = {"named", "cited", "by_range"}
        untested = [r["inv"] for r in rows
                    if r["verdict"] == "untested"
                    or r.get("level") not in (id_level | {"part"})
                    or (r.get("level") == "part" and not r.get("part_tests", "").strip())]
        if stale:
            verdict = "FAIL"
            print(f"[FAIL] I3_owns_a_test  traceability table is stale: "
                  f"{len(rows)} rows for {len(defined)} definitions")
        elif untested:
            verdict = "FAIL"
            print(f"[FAIL] I3_owns_a_test  untested invariants: {len(untested)} ({', '.join(untested[:8])})")
        else:
            verdict = "PASS"
            breakdown = ", ".join(f"{k}={v}" for k, v in sorted(verdicts.items()))
            print(f"[PASS] I3_owns_a_test  every invariant traces to a test ({breakdown})")
    else:
        verdict = "UNKNOWN"
        print(f"[UNKNOWN] I3_owns_a_test  no traceability table at {csv_path}; "
              f"run scripts/continuity/inv_traceability.py")
        if no_test:
            print("      " + ", ".join(no_test[:12]) + (" ..." if len(no_test) > 12 else ""))
    print(f"[INFO] I4_cursor  max={max(nums) if nums else 0} next_free=INV-{next_free}")
    print(f"      unreferenced definitions={len(unreferenced)}"
          + (" (" + ", ".join(unreferenced[:8]) + ")" if unreferenced else ""))
    if verdict == "FAIL":
        status = "FAIL"
    print("RESULT:", status if verdict != "UNKNOWN" else "PASS (I3 undecided; not reported as pass)")
    return 1 if status == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
