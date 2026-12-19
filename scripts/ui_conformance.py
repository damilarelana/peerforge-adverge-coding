#!/usr/bin/env python3
"""ui_conformance.py — derive reports/UI_CONFORMANCE.md from the specification.

A clause is "tested" when the test id named in its invariant row appears in
scripts/. Presence is not proof of strength: the report says so, and the
behavioural coverage lives in ui_smoke_test.mjs. This script exists so the
report is regenerated, never hand-edited — the claim Part 355 §355.6 makes.

  python3 scripts/ui_conformance.py
"""
import re
from pathlib import Path

_HERE = Path(__file__).resolve()
ROOT = _HERE.parents[1]
CHECKOUT = next((parent for parent in _HERE.parents
                 if (parent / "design").is_dir() and (parent / "development").is_dir()),
                ROOT)
SPEC = CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"
OUT = ROOT / "reports" / "UI_CONFORMANCE.md"
LO, HI = 5168, 5205


def main():
    spec = SPEC.read_text(encoding="utf-8")
    rows = []
    for line in spec.splitlines():
        m = re.match(r"^\| (INV-5\d{3}) \| [HM] \| (.+?) \| (T-[A-Z0-9]+-\d+) \|$", line)
        if m and LO <= int(m.group(1)[4:]) <= HI:
            rows.append((m.group(1), m.group(2), m.group(3)))
    evidence = "".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for base in ("scripts", "tests", "adverge")
        for p in (ROOT / base).rglob("*")
        if p.suffix in (".py", ".mjs")
    )
    tested = sum(1 for _i, _s, t in rows if t in evidence)
    lines = [
        f"# UI conformance snapshot (INV-{LO}..INV-{HI})",
        "",
        "Derived from the specification by `scripts/ui_conformance.py`. A clause is "
        "**tested** when its invariant row's test id appears in `scripts/`; "
        "**declared-only** when it does not. Presence is not proof of strength: a "
        "static check guards drift, it does not exercise the page. Behavioural "
        "coverage lives in `ui_smoke_test.mjs`.",
        "",
        "| INV | Clause (short) | Test | Evidence |",
        "|---|---|---|---|",
    ]
    for inv, stmt, test in rows:
        lines.append(
            f"| {inv} | {stmt.replace('|', '/')[:88]} | {test} | "
            f"{'tested' if test in evidence else 'declared-only'} |"
        )
    lines += [
        "",
        f"**{tested} of {len(rows)}** clauses have a named test that exists in "
        f"`scripts/`; the other {len(rows) - tested} are the build queue.",
        "",
        "## Method",
        "",
        f"- Read every `INV-{LO}..INV-{HI}` row whose table row names a test id.",
        "- Search `scripts/`, `tests/`, and `adverge/` for that id. The smoke test names its ids in the "
        "assertion label; the static verifier names them in each check's docstring.",
        "- Presence is not proof of strength; a comment is not a test.",
        "- Regenerate after any Part edit: `python3 scripts/ui_conformance.py`.",
        "",
    ]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"{tested}/{len(rows)} tested -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
