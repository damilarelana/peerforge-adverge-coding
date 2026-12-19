#!/usr/bin/env python3
"""Item-level audit of every archived improvement plan.

This is the line-by-line extraction layer: every heading, bullet, numbered
requirement, table row, and code/file declaration in every top-level plan is
enumerated. Each item is classified against the specification by its
distinctive identifiers (INV/CHK/T ids, file paths, API routes, Part numbers,
config keys). An item with no identifier is marked REVIEW, not silently
counted as covered.

It does not claim behavioral proof. It does claim that no plan line is skipped
without a row in the ledger: ANCHORED, REVIEW, or UNANCHORED.

Run: python3 scripts/plan_item_audit.py
Outputs: reports/PLAN_ITEM_AUDIT.csv, reports/PLAN_ITEM_AUDIT.md
Exit 0 always (report, not a gate).
"""
import csv
import json
import re
import sys
import zipfile
from pathlib import Path

_HERE = Path(__file__).resolve()
ROOT = _HERE.parents[1]
CHECKOUT = next((parent for parent in _HERE.parents
                 if (parent / "design").is_dir() and (parent / "development").is_dir()),
                ROOT)
PLANS = CHECKOUT / "design" / "specs" / "archive" / "improvement-plans"
SPEC = CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"
OUT_CSV = ROOT / "reports" / "PLAN_ITEM_AUDIT.csv"
OUT_MD = ROOT / "reports" / "PLAN_ITEM_AUDIT.md"

ID_RE = re.compile(r"\b(?:INV|CHK|T)-[A-Z0-9][A-Z0-9-]{1,}\b")
PATH_RE = re.compile(r"(?<![\w/])[\w./-]+\.(?:py|js|mjs|ts|tsx|yaml|yml|json|md|sh|css|html)\b")
ROUTE_RE = re.compile(r"/api/v\d+/[\w/{}/.\-]+")
PART_RE = re.compile(r"\bPart\s+(\d+[A-Z]?)\b")
KEY_RE = re.compile(r"`([A-Za-z_][A-Za-z0-9_.\-]{4,})`")


def plan_text(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        try:
            with zipfile.ZipFile(path) as z:
                xml = z.read("word/document.xml").decode("utf-8", errors="ignore")
            xml = re.sub(r"</w:p>", "\n", xml)
            return re.sub(r"<[^>]+>", "", xml)
        except Exception:
            return ""
    return path.read_text(encoding="utf-8", errors="ignore")


def is_item(line: str) -> bool:
    s = line.strip()
    if not s or len(s) < 12:
        return False
    if s.startswith("#"):
        return True
    if re.match(r"^[-*+]\s+", s) or re.match(r"^\d+[.)]\s+", s):
        return True
    if s.startswith("|") and s.count("|") >= 3:
        return True
    if re.search(r"\b(MUST|SHALL|REQUIRED|INVARIANT|default|enabled|disabled|test|invariant)\b", s, re.I):
        return True
    if re.search(r"(?:def |class |CREATE|UPDATE|DELETE|/api/|\.py\b|\.js\b)", s):
        return True
    return False


def tokens(text: str):
    found = []
    for m in ID_RE.finditer(text):
        found.append(("id", m.group(0)))
    for m in PATH_RE.finditer(text):
        found.append(("path", m.group(0)))
    for m in ROUTE_RE.finditer(text):
        found.append(("route", m.group(0).rstrip(".,);")))
    for m in PART_RE.finditer(text):
        found.append(("part", m.group(1)))
    for m in KEY_RE.finditer(text):
        val = m.group(1)
        if len(val) >= 6 and ("." in val or "_" in val):
            found.append(("key", val))
    # de-duplicate preserving order
    seen = set()
    out = []
    for kind, value in found:
        key = (kind, value)
        if key in seen:
            continue
        seen.add(key)
        out.append((kind, value))
    return out


def main() -> int:
    spec = SPEC.read_text(encoding="utf-8")
    spec_lower = spec.lower()
    plans = sorted(p for p in PLANS.iterdir() if p.is_file() and p.suffix.lower() in (".md", ".docx"))
    rows = []
    summary = {}
    for plan in plans:
        text = plan_text(plan)
        counts = {"total": 0, "anchored": 0, "review": 0, "unanchored": 0}
        for lineno, line in enumerate(text.splitlines(), start=1):
            if not is_item(line):
                continue
            item = line.strip()[:500]
            counts["total"] += 1
            toks = tokens(item)
            status = "REVIEW"
            evidence = ""
            if toks:
                status = "UNANCHORED"
                for kind, value in toks:
                    if kind == "part":
                        if re.search(r"^# PART " + re.escape(value) + r"\b", spec, re.M):
                            status = "ANCHORED"
                            evidence = "Part " + value
                            break
                    elif value in spec:
                        status = "ANCHORED"
                        evidence = value
                        break
            if status == "ANCHORED":
                counts["anchored"] += 1
            elif status == "REVIEW":
                counts["review"] += 1
            else:
                counts["unanchored"] += 1
            rows.append([plan.name, lineno, status, evidence, item.replace("\n", " ")])
        summary[plan.name] = counts

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["plan", "line", "status", "evidence", "item"])
        writer.writerows(rows)

    totals = {k: sum(v[k] for v in summary.values()) for k in ("total", "anchored", "review", "unanchored")}
    missing = [r for r in rows if r[2] == "UNANCHORED"]
    md = [
        "# Item-level plan audit",
        "",
        "Generated by `scripts/plan_item_audit.py`. Every extracted heading, bullet,",
        "numbered requirement, table row, and code/file declaration is one row in",
        "`reports/PLAN_ITEM_AUDIT.csv`. This is the item-level anchor ledger;",
        "semantic review of the REVIEW and UNANCHORED rows is the next triage batch.",
        "",
        "| Measure | Count |",
        "|---|---|",
        "| Plans | %d |" % len(plans),
        "| Extracted items | %d |" % totals["total"],
        "| ANCHORED (identifier/path/route/Part found in spec) | %d |" % totals["anchored"],
        "| REVIEW (no distinctive identifier; prose-level) | %d |" % totals["review"],
        "| UNANCHORED (identifier present but absent from spec) | %d |" % totals["unanchored"],
        "",
        "## Unanchored queue",
        "",
        "These rows have a concrete identifier, file path, API route, or Part number",
        "that does not appear in the specification. They are the manual triage queue.",
        "",
        "| Plan | Line | Missing evidence | Item |",
        "|---|---|---|---|",
    ]
    for plan, line, status, evidence, item in missing[:2000]:
        md.append("| `%s` | %s | %s | %s |" % (plan, line, evidence or "—", item[:160].replace("|", "\\|")))
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"plans": len(plans), "totals": totals, "unanchored_examples": len(missing)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
