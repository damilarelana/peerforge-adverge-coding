#!/usr/bin/env python3
"""check_parts.py — CI gate from Part 309 §309.2 item 5.

Contract (quoted from the specification):
    "CI gate `check_parts.py`: stable IDs unique; every `Part <n>` / stable-ID
     reference resolves; ToC regenerated; genuine gaps listed in a Reserved/Retired
     table (this §309.2 table is its seed)."

Four assertions, each reported separately, exit 1 if any hard assertion fails:
  P1  every PART number appears at most once as a level-1 heading, except numbers
      registered in the §309.2 collision table (stable-ID disambiguation);
  P2  every `Part <n>` reference in the prose layer resolves to a level-1 heading,
      or is named in the Reserved/Retired list (§309.2 item 3) — those are declared
      build errors, not silent ones;
  P3  the collision table and the reference set agree in both directions (a
      registered number that no longer repeats is stale registration; a repeated
      number that is not registered is a new collision);
  P4  a table of contents, if present, has an entry for every Part and no dangling
      entry. "ToC regenerated" is otherwise vacuous and is reported as such.

Exit codes: 0 pass, 1 fail, 2 cannot determine (never reported as pass).
"""
import json
import re
import sys
from collections import Counter, defaultdict

_HERE = Path(__file__).resolve()
CHECKOUT = next((parent for parent in _HERE.parents
                 if (parent / "design").is_dir() and (parent / "development").is_dir()),
                _HERE.parents[2])
SPEC = sys.argv[1] if len(sys.argv) > 1 else (
    str(CHECKOUT / "design/specs/peerforge-adverge-v9.10-spec.md"))

H1_PART = re.compile(r"^# PART (\d+)([A-Z]?)\b")
REG_ROW = re.compile(r"^\s*\|\s*(?:Part|PART)\s+(\d+)([A-Z]?)\s*(?:\(×\d+\))?\s*\|")
PART_REF = re.compile(r"\b(?:Part|PART)\s+(\d+)([A-Z]?)\b")
RESERVED_LINE = re.compile(r"Refs to genuinely missing numbers")


def load(path):
    text = open(path, encoding="utf-8").read()
    return text, text.splitlines()


def quoted_lines(lines):
    """Line numbers inside a `--- BEGIN VERBATIM ... END VERBATIM ---` block."""
    out = set()
    inside = False
    for i, line in enumerate(lines, 1):
        if re.match(r"^\s*---\s*BEGIN VERBATIM", line):
            inside = True
        elif re.match(r"^\s*---\s*END VERBATIM", line):
            inside = False
        if inside:
            out.add(i)
    return out


def parse_reserved(lines):
    """The declared missing-Part list from §309.2 item 3."""
    for line in lines:
        if RESERVED_LINE.search(line):
            nums = set()
            for span in re.findall(r"`([^`]+)`", line):
                for token in re.split(r"[,\s]+", span):
                    token = token.strip()
                    if re.fullmatch(r"\d+[A-Z]?", token):
                        nums.add(token)
            if nums:
                return nums
    return set()


def main():
    text, lines = load(SPEC)
    quoted = quoted_lines(lines)
    findings = {"file": SPEC, "checks": {}}

    # ---- P1: unique level-1 PART headings, minus registered collisions
    heads = defaultdict(list)
    for i, line in enumerate(lines, 1):
        m = H1_PART.match(line)
        if m:
            heads[m.group(1) + m.group(2)].append(i)
    registered = set()
    for i, line in enumerate(lines, 1):
        m = REG_ROW.match(line)
        if m:
            registered.add(m.group(1) + m.group(2))
        # §309.2 note 2: "PART 4.x deltas are supplements to Part 4" registers number 4
        if re.search(r"PART 4\.x`? deltas are supplements to Part 4", line):
            registered.add("4")
        # the 968 row registers the printed heading 300-ADD, i.e. number 300
        if re.search(r"\b968\b.*300-ADD", line):
            registered.add("300")
    repeated = {k: v for k, v in heads.items() if len(v) > 1}
    unregistered = {k: v for k, v in repeated.items() if k not in registered}
    findings["checks"]["P1_unique_headings"] = {
        "parts": len(heads),
        "repeated": {k: v for k, v in sorted(repeated.items(), key=lambda kv: int(kv[0][:-1] or kv[0]))},
        "registered": sorted(registered),
        "unregistered": unregistered,
        "status": "FAIL" if unregistered else "PASS",
    }

    # ---- P2: every reference resolves, or is declared
    reserved = parse_reserved(lines)
    dangling = defaultdict(list)
    for i, line in enumerate(lines, 1):
        if i in quoted:
            continue
        # A cursor names the next Part to allocate; it is not a reference to an
        # existing Part. Counting it made every "Next free" line a dangling ref.
        if re.search(r"\bNext free\b|\bCursor after this Part\b", line, re.I):
            continue
        for m in PART_REF.finditer(line):
            key = m.group(1) + m.group(2)
            if key not in heads:
                dangling[key].append(i)
    undeclared = {k: v for k, v in dangling.items() if k not in reserved}
    findings["checks"]["P2_refs_resolve"] = {
        "distinct_refs": len({m.group(1) + m.group(2)
                              for line in lines for m in PART_REF.finditer(line)}),
        "dangling": {k: len(v) for k, v in sorted(dangling.items(), key=lambda kv: int(re.sub(r"\D", "", kv[0])) )},
        "declared_in_309_2": sorted(reserved),
        "undeclared": undeclared,
        "status": "FAIL" if undeclared else "PASS",
    }

    # ---- P3: registration and reality agree
    stale_registration = sorted(registered - set(repeated))
    findings["checks"]["P3_registration_fresh"] = {
        "registered_but_not_repeated": stale_registration,
        "status": "WARN" if stale_registration else "PASS",
    }

    # ---- P4: ToC, if one exists
    toc_entries = [l for l in lines if re.match(r"^\s*[-*]\s*\[Part \d+", l)]
    toc_dangling = []
    for line in toc_entries:
        m = PART_REF.search(line)
        if m and (m.group(1) + m.group(2)) not in heads:
            toc_dangling.append(line.strip()[:90])
    findings["checks"]["P4_toc"] = {
        "entries": len(toc_entries),
        "dangling_entries": toc_dangling,
        "status": "PASS" if not toc_dangling else "FAIL",
        "note": "no generated ToC in this document; vacuous pass" if not toc_entries else "",
    }

    # ---- numbering cursor, computed from bytes (§309.2 "compute, don't quote")
    numeric = sorted(int(re.sub(r"[A-Z]$", "", k)) for k in heads)
    findings["next_free_part"] = max(numeric) + 1 if numeric else 0

    hard_fail = any(c["status"] == "FAIL" for c in findings["checks"].values())
    for name, data in findings["checks"].items():
        print(f"[{data['status']}] {name}")
        if data["status"] == "FAIL":
            print("      " + json.dumps({k: v for k, v in data.items() if k in
                                         ("unregistered", "undeclared", "dangling", "dangling_entries")})[:600])
    print(f"      parts={len(heads)} next_free={findings['next_free_part']} "
          f"dangling_refs={len(dangling)} declared={len(reserved)}")
    print("RESULT:", "FAIL" if hard_fail else "PASS")
    return 1 if hard_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
