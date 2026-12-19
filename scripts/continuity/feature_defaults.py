#!/usr/bin/env python3
"""feature_defaults.py — inventory every `"enabled": true|false` switch (W3).

The complaint behind this workstream is that "enabled by default" often means "the
config key exists", not "the feature works". This script does not judge intent; it
collects the evidence a human needs to decide, one row per switch:

  key            nearest enclosing block name (JSON `"k": {` or YAML `k:`)
  part           owning `# PART` heading
  enabled        true / false as written
  stub_signals   STUB markers, NotImplementedError, bare `pass`, `return {}`/`[]`
                 inside the owning Part — the evidence that the body may be inert
  disposition    keep_on | keep_off | review   (rule below, stated in the CSV header)
  confidence     high when the Part carries an explicit STUB marker naming the key,
                 low when the signal is only a heuristic

Rule:
  enabled=false                                  -> keep_off   (needs a stated reason)
  enabled=true and the Part has no stub signal    -> keep_on
  enabled=true and the Part has a stub signal     -> review     (declare or flip)
  enabled=true and the Part names the key as STUB -> review, high confidence

Writes FOUNDATIONS/feature_defaults.csv. Never edits the specification: 459 switches
are not a sweep, they are 459 decisions.
"""
import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

_HERE = Path(__file__).resolve()
ROOT = _HERE.parents[2]  # application root (development/code)
CHECKOUT = next((parent for parent in _HERE.parents
                 if (parent / "design").is_dir() and (parent / "development").is_dir()),
                ROOT)
SPEC = CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"
OUT = ROOT / "FOUNDATIONS" / "feature_defaults.csv"

PART_H = re.compile(r"^# PART (\d+)([A-Z]?)\b")
SWITCH = re.compile(r'"([a-z0-9_]+)"\s*:\s*(true|false)\b|^\s*([a-z0-9_]+)\s*:\s*(true|false)\s*$')
BLOCK = re.compile(r'^\s*"([a-z0-9_]+)"\s*:\s*\{\s*$|^([a-z0-9_]+):\s*$')
STUB = re.compile(r"STUB|NotImplementedError|raise StubNotImplemented|TODO")

def main():
    lines = SPEC.read_text(encoding="utf-8").splitlines()

    owner = []
    current = None
    for line in lines:
        m = PART_H.match(line)
        if m:
            current = m.group(1) + m.group(2)
        owner.append(current)

    # per-Part stub evidence
    part_stub_lines = defaultdict(list)
    for i, line in enumerate(lines):
        if STUB.search(line) and not re.search(r"(BANNED|forbidden|must not|never|zero |no )", line, re.I):
            part_stub_lines[owner[i]].append(i + 1)
    part_stub_text = {p: "\n".join(lines[n - 1] for n in v[:200]) for p, v in part_stub_lines.items()}

    rows = []
    for i, line in enumerate(lines):
        m = SWITCH.search(line)
        if not m:
            continue
        key = m.group(1) or m.group(3)
        enabled = (m.group(2) or m.group(4)) == "true"
        # nearest enclosing block name above
        block = ""
        for j in range(i, max(i - 15, -1), -1):
            b = BLOCK.match(lines[j])
            if b:
                block = b.group(1) or b.group(2)
                break
        part = owner[i]
        stub_hits = len(part_stub_lines.get(part, []))
        names_key = bool(part_stub_text.get(part) and re.search(re.escape(key), part_stub_text[part]))
        if not enabled:
            disposition, conf = "keep_off", "high"
        elif names_key:
            disposition, conf = "review", "high"
        elif stub_hits:
            disposition, conf = "review", "low"
        else:
            disposition, conf = "keep_on", "high"
        rows.append({"line": i + 1, "part": part, "block": block, "key": key,
                     "enabled": "true" if enabled else "false",
                     "stub_signals_in_part": stub_hits,
                     "stub_names_key": "yes" if names_key else "no",
                     "disposition": disposition, "confidence": conf,
                     "text": line.strip()[:110]})

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    on = [r for r in rows if r["enabled"] == "true"]
    off = [r for r in rows if r["enabled"] == "false"]
    disp = Counter(r["disposition"] for r in rows)
    review_high = [r for r in rows if r["disposition"] == "review" and r["confidence"] == "high"]
    print(f"switches={len(rows)} -> {OUT.relative_to(ROOT)}")
    print(f"  enabled=true  {len(on)}")
    print(f"  enabled=false {len(off)}")
    print(f"  disposition   " + ", ".join(f"{k}={v}" for k, v in sorted(disp.items())))
    print(f"  review@high   {len(review_high)}  (Part names the key as a stub while the key is on)")
    for r in review_high[:12]:
        print(f"    line {r['line']} Part {r['part']} {r['block']}.{r['key']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
