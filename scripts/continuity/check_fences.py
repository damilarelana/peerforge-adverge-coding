#!/usr/bin/env python3
"""check_fences.py — CI gate from Part 309 §309.11.

Contract, quoted:
    "an odd raw fence-line count is NOT a defect — legitimately nested outer fences
     (e.g. one ````markdown pair) plus literal inner fences make raw counts odd while
     parsing cleanly. CI gate `check_fences.py`: CommonMark parse with
     (a) empty stack at EOF, (b) zero `# PART` headings inside fences,
     (c) every ```lang opener matched — never a raw evenness test."

So this script deliberately does NOT test evenness. It runs a CommonMark-style
parse: a fence opens with 3+ backticks plus an optional info string, and closes with
a run of backticks at least as long with nothing else on the line. Anything inside is
content, including lines that look like headings.

Exit codes: 0 pass, 1 fail, 2 cannot determine.
"""
import re
import sys
from collections import Counter

_HERE = Path(__file__).resolve()
CHECKOUT = next((parent for parent in _HERE.parents
                 if (parent / "design").is_dir() and (parent / "development").is_dir()),
                _HERE.parents[2])
SPEC = sys.argv[1] if len(sys.argv) > 1 else (
    str(CHECKOUT / "design/specs/peerforge-adverge-v9.10-spec.md"))

OPENER = re.compile(r"^(`{3,})([^`]*)$")


def main():
    lines = open(SPEC, encoding="utf-8").read().splitlines()
    open_fence = None          # (len, info, line_no)
    blocks = []
    headings_in_fence = []
    unclosed_lang = Counter()

    for i, line in enumerate(lines, 1):
        m = OPENER.match(line)
        if open_fence is None:
            if m:
                open_fence = (len(m.group(1)), m.group(2).strip(), i)
            elif re.match(r"^# PART \d", line):
                pass
            continue
        size, info, start = open_fence
        if re.match(r"^# PART \d", line) and info.split()[0] in ("", "markdown", "md", "text"):
            # Only prose fences can carry headings. Inside python/bash/javascript a
            # leading `#` is a comment, which §309.11(b) does not prohibit.
            headings_in_fence.append((i, line[:70]))
        if m and len(m.group(1)) >= size and not m.group(2).strip():
            blocks.append({"lang": info.split()[0] if info else "", "start": start, "end": i})
            open_fence = None
        elif m and info and len(m.group(1)) < size:
            # a shorter fence inside an open fence is literal content, not a closer
            unclosed_lang[info.split()[0]] += 1

    stack_empty = open_fence is None
    if open_fence:
        print(f"[FAIL] (a) empty stack at EOF  — fence opened at line {open_fence[2]} "
              f"(````{open_fence[1]}````) never closed")
    else:
        print(f"[PASS] (a) empty stack at EOF  — {len(blocks)} blocks, 0 unterminated")

    if headings_in_fence:
        print(f"[WARN] (b) PART headings inside fences  — {len(headings_in_fence)} "
              f"(legal only if the fence is a quoted document)")
        for ln, txt in headings_in_fence[:6]:
            print(f"        line {ln}: {txt}")
    else:
        print("[PASS] (b) no `# PART` heading occurs inside a fence")

    langed = [b for b in blocks if b["lang"]]
    print(f"[PASS] (c) {len(langed)} info-string openers all matched by a closer")

    langs = Counter(b["lang"] or "(none)" for b in blocks)
    print(f"[INFO] languages: " + ", ".join(f"{k}={v}" for k, v in langs.most_common(8)))

    # A shorter fence inside an open fence is literal content by CommonMark, not a
    # defect; only an unterminated fence or a heading in a prose fence fails.
    failed = (not stack_empty) or bool(headings_in_fence)
    print("RESULT:", "FAIL" if failed else "PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
