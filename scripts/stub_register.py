#!/usr/bin/env python3
"""Write reports/STUB_REGISTER.csv + reports/STUB_RECONCILIATION.md (v9.9).

Definition (normative for this file)
------------------------------------
A *hard stub site* is a line that is BOTH

  (a) inside a fenced **python** code block (info string ``python``,
      ``python-fragment``, ``python-signature`` or ``python-pseudocode``), and
  (b) executable code at the stub position: it either raises
      ``NotImplementedError`` / ``StubNotImplemented``, or it carries an
      explicit ``# STUB`` / ``# placeholder`` marker on a ``def`` / ``class`` /
      ``return`` / assignment line.

A ``# STUB`` / ``# placeholder`` that appears only in prose, in a table, or on
a comment-only line is NOT a hard stub site. Comment-only declarations that
still return a placeholder value are reported separately as *soft
placeholders* so nothing is hidden, but they do not inflate the register.

Fence state comes from a CommonMark parser (``markdown-it-py``), not from
naive triple-backtick toggling: the specification's ASCII diagrams contain
backticks and would otherwise corrupt the state machine. If the parser is
missing the script fails closed instead of guessing.

The register is regenerated from the bytes; never hand-edit the CSV.
"""

from __future__ import annotations

import csv
import os
import re
import sys

try:
    from markdown_it import MarkdownIt
except ImportError:  # pragma: no cover - fail closed, never guess
    sys.exit("stub_register.py: markdown-it-py is required (pip install markdown-it-py)")

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # app root
CHECKOUT = os.path.dirname(os.path.dirname(REPO))
SPEC = os.path.join(CHECKOUT, "design", "specs", "peerforge-adverge-v9.10-spec.md")
OUT = os.path.join(REPO, "reports", "STUB_REGISTER.csv")
RECON = os.path.join(REPO, "reports", "STUB_RECONCILIATION.md")

PART_RE = re.compile(r"^#\s*PART\s+([0-9]+(?:\.[0-9]+)*)")
MARK_RE = re.compile(r"#\s*(STUB|placeholder)", re.IGNORECASE)
RAISE_RE = re.compile(r"\braise\s+(?:NotImplementedError|StubNotImplemented)")
TEST_RE = re.compile(r"\bT-[A-Z0-9]+(?:-[A-Z0-9]+)*-[0-9]+\b")
DEF_RE = re.compile(r"(?:def|class)\s+([A-Za-z_][A-Za-z0-9_]*)")
IMPORT_RE = re.compile(r"from\s+\S+\s+import\s+([A-Za-z_][A-Za-z0-9_]*)")
ASSIGN_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=")
# A regular-expression literal that *describes* a stub marker is not a stub.
REGEX_DEF_RE = re.compile(r"(?:\b[A-Za-z_][A-Za-z0-9_]*_RE\s*=\s*re\.compile|\bre\.compile\()")

PYTHON_INFOS = ("python", "python-fragment", "python-signature", "python-pseudocode")


def part_of(n: int, parts: list[tuple[int, str]]) -> str:
    cur = "0"
    for ln, p in parts:
        if ln <= n:
            cur = p
        else:
            break
    return cur


def symbol_of(line: str) -> str:
    m = DEF_RE.search(line)
    if m:
        return m.group(1)
    m = IMPORT_RE.search(line)
    if m:
        return m.group(1)
    m = ASSIGN_RE.match(line)
    return m.group(1) if m else ""


def python_fence_ranges(text: str) -> tuple[list[tuple[int, int]], int]:
    """Return (start_line, end_line) 1-based inclusive for python fences."""
    toks = MarkdownIt("commonmark").parse(text)
    ranges: list[tuple[int, int]] = []
    unclosed = 0
    for tok in toks:
        if tok.type != "fence":
            continue
        info = (tok.info or "").strip().split()[0] if (tok.info or "").strip() else ""
        if info not in PYTHON_INFOS:
            continue
        if tok.map is None:
            unclosed += 1
            continue
        ranges.append((tok.map[0] + 1, tok.map[1]))
    return ranges, unclosed


def fence_of(n: int, ranges: list[tuple[int, int]]) -> tuple[int, int] | None:
    for a, b in ranges:
        if a <= n <= b:
            return a, b
    return None


def main() -> int:
    text = open(SPEC, encoding="utf-8").read()
    lines = text.split("\n")
    parts = []
    for i, line in enumerate(lines, 1):
        m = PART_RE.match(line)
        if m:
            parts.append((i, m.group(1)))

    ranges, unclosed = python_fence_ranges(text)

    rows = []
    soft = []
    rejected = []
    for i, line in enumerate(lines, 1):
        marked = bool(MARK_RE.search(line))
        raised = bool(RAISE_RE.search(line))
        if not (marked or raised):
            continue
        span = fence_of(i, ranges)
        stripped = line.strip()
        if span is None:
            rejected.append((i, "outside-python-fence", stripped[:104]))
            continue
        if REGEX_DEF_RE.search(line):
            rejected.append((i, "regex-literal", stripped[:104]))
            continue
        if stripped.startswith("#"):
            # A comment that names a stub is a declaration, not executable code.
            soft.append((i, span, stripped[:104]))
            continue
        is_code_position = bool(
            raised
            or (marked and (DEF_RE.search(line) or ASSIGN_RE.match(line)
                            or re.search(r"\breturn\b|\byield\b", line)))
        )
        if not is_code_position:
            soft.append((i, span, stripped[:104]))
            continue
        if raised:
            kind, behaviour = "interface-stub", "raise"
        elif "placeholder" in line.lower():
            kind, behaviour = "declared-placeholder", "deferred"
        else:
            kind = "declared-stub"
            behaviour = "return-empty" if "return []" in line else "deferred"
        tests = TEST_RE.findall(line)
        rows.append({
            "line": i,
            "part": part_of(i, parts),
            "kind": kind,
            "behaviour": behaviour,
            "symbol": symbol_of(line),
            "test": tests[0] if tests else "",
            "evidence": stripped[:96].replace(",", ";"),
        })

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    fields = ["id", "line", "owning_part", "kind", "symbol", "behaviour",
              "default_state", "test", "promotion_ticket", "evidence"]
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({
                "id": "STUB-L%d" % r["line"],
                "line": r["line"],
                "owning_part": r["part"],
                "kind": r["kind"],
                "symbol": r["symbol"],
                "behaviour": r["behaviour"],
                "default_state": "declared-fail-closed",
                "test": r["test"],
                "promotion_ticket": "BUILD-TIME",
                "evidence": r["evidence"],
            })

    kinds: dict[str, int] = {}
    per_part: dict[str, int] = {}
    for r in rows:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
        per_part[r["part"]] = per_part.get(r["part"], 0) + 1

    print("register:", OUT)
    print("python fences:", len(ranges), "unclosed:", unclosed)
    print("hard sites:", len(rows), "soft placeholders:", len(soft),
          "rejected:", len(rejected))
    print("kinds:", kinds)

    md = []
    md.append("# STUB_REGISTER reconciliation (v9.10)")
    md.append("")
    md.append("Generated from `design/specs/peerforge-adverge-v9.10-spec.md` by")
    md.append("`scripts/stub_register.py`. Regenerate after any spec edit; never")
    md.append("hand-edit the CSV.")
    md.append("")
    md.append("## Definition of a hard stub site")
    md.append("")
    md.append("A hard site is a line that is (a) inside a fenced **python** block")
    md.append("(`python`, `python-fragment`, `python-signature`,")
    md.append("`python-pseudocode`) and (b) executable at the stub position: it")
    md.append("raises `NotImplementedError` / `StubNotImplemented`, or it carries")
    md.append("an explicit `# STUB` / `# placeholder` marker on a `def` / `class` /")
    md.append("`return` / assignment line.")
    md.append("")
    md.append("The fence state is computed with a CommonMark parser, so backticks")
    md.append("inside ASCII diagrams cannot flip the state. Lines that merely NAME")
    md.append("the exception (prose, tables, comments between fences) and regex")
    md.append("literals that *detect* stub markers are not sites.")
    md.append("")
    md.append("## Computed counts")
    md.append("")
    md.append("| Kind | Sites |")
    md.append("|---|---|")
    for k in sorted(kinds):
        md.append("| %s | %d |" % (k, kinds[k]))
    md.append("| **hard total** | **%d** |" % len(rows))
    md.append("| soft placeholders (comment-only declarations) | %d |" % len(soft))
    md.append("| rejected non-sites | %d |" % len(rejected))
    md.append("")
    md.append("## By owning Part")
    md.append("")
    md.append("| Part | Sites |")
    md.append("|---|---|")
    for p in sorted(per_part, key=lambda x: (len(x), x)):
        md.append("| %s | %d |" % (p, per_part[p]))
    md.append("")
    md.append("## Soft placeholders (declared in comments, not counted as hard sites)")
    md.append("")
    md.append("These return a placeholder value but carry no hard callable contract.")
    md.append("They are enumerated so the register is not mistaken for a full census of")
    md.append("every unfinished behaviour.")
    md.append("")
    md.append("| Line | Fence start | Text |")
    md.append("|---|---|---|")
    for i, span, t in soft:
        md.append("| %d | %d | %s |" % (i, span[0], t.replace("|", "\\|")))
    md.append("")
    md.append("## Rejected non-sites")
    md.append("")
    md.append("| Line | Reason | Text |")
    md.append("|---|---|---|")
    for i, reason, t in rejected:
        md.append("| %d | %s | %s |" % (i, reason, t.replace("|", "\\|")))
    md.append("")
    md.append("## Reconciliation against the spec's own claims")
    md.append("")
    md.append("| Claim | Where | Computed reality |")
    md.append("|---|---|---|")
    md.append("| 88 declared STUBs (45 interface + 14 runtime) | banner timeline | "
              "45+14 = 59 by its own arithmetic; %d hard code sites exist |" % len(rows))
    md.append("| every stub is declared and register-gated | Part 309 | true only "
              "once this register exists; the register is generated, not asserted |")
    md.append("| doctor --stubs lists all 88 | PB.1 | the spec's check_stubs() body "
              "is itself a stub returning zeroed counters |")
    with open(RECON, "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print("reconciliation:", RECON)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
