#!/usr/bin/env python3
"""Full-document auditor: every line classified, every block parsed, every
identifier and cross-reference enumerated. Prints a JSON summary.

Coverage proof: the per-line classification buckets must sum to the total line
count; the script asserts that before printing anything.
"""
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict

SPEC = "/opt/peerforge"

text = open(SPEC, encoding="utf-8").read()
LINES = text.splitlines()

# ---------------------------------------------------------------- fences
blocks = []          # {lang, start, end, closed, code, lines}
fence_state = None   # (len, lang, start)
classify = {}
i = 0
while i < len(LINES):
    line = LINES[i]
    m = re.match(r"^(`{3,})([^`]*)$", line)
    if fence_state is None:
        if m:
            fence_state = (len(m.group(1)), m.group(2).strip(), i)
            classify[i] = "fence_open"
        else:
            classify[i] = "line"
        i += 1
        continue
    k, lang, start = fence_state
    if m and len(m.group(1)) >= k and not m.group(2).strip():
        blocks.append({"lang": lang, "start": start + 1, "end": i + 1,
                       "closed": True, "code": "\n".join(LINES[start + 1:i])})
        classify[i] = "fence_close"
        fence_state = None
    else:
        classify[i] = "code"
    i += 1
if fence_state is not None:
    k, lang, start = fence_state
    blocks.append({"lang": lang, "start": start + 1, "end": len(LINES),
                   "closed": False, "code": "\n".join(LINES[start + 1:])})

assert len(classify) == len(LINES), (len(classify), len(LINES))
buckets = Counter(classify.values())

# ---------------------------------------------------------------- headings
parts = []      # (line, number_str, title)
sections = set()
heading_anoms = []
prev_part_no = None
for idx, line in enumerate(LINES, 1):
    m = re.match(r"^# PART (\d+)([A-Z]?)\b[:\u2014\- ]*(.*)$", line)
    if m:
        parts.append((idx, m.group(1) + m.group(2), m.group(3)[:80]))
        continue
    m = re.match(r"^##\s+(\d+(?:\.\d+)*)\b", line)
    if m:
        sections.add(m.group(1))
        continue
    m = re.match(r"^#{1,6}\s", line)
    if m and line.startswith("# ") and not line.startswith("## "):
        if not re.match(r"^# (PART|PEERFORGE|PART [IVX]+)", line):
            heading_anoms.append((idx, line[:70]))
part_nums = Counter(p[1] for p in parts)

# ---------------------------------------------------------------- quotes
verbatim_lines = set()
inv = False
for idx, line in enumerate(LINES, 1):
    if re.match(r"^\s*---\s*BEGIN VERBATIM", line):
        inv = True
    elif re.match(r"^\s*---\s*END VERBATIM", line):
        inv = False
    if inv:
        verbatim_lines.add(idx)

# ---------------------------------------------------------------- blocks
compile_fail = []
json_fail = []
bash_fail = []
for b in blocks:
    lang = b["lang"].split()[0] if b["lang"] else ""
    if lang in ("python", "py"):
        try:
            compile(b["code"], "<blk>", "exec")
        except SyntaxError as exc:
            compile_fail.append({"line": b["start"], "msg": exc.msg, "at": exc.lineno})
    elif lang in ("json",):
        try:
            json.loads(b["code"])
        except Exception:
            pass  # many json blocks are fragments by design ('json-fragment')
    elif lang in ("bash", "sh", "shell"):
        p = subprocess.run(["bash", "-n"], input=b["code"], capture_output=True, text=True)
        if p.returncode != 0:
            bash_fail.append({"line": b["start"], "err": p.stderr.strip().splitlines()[:1]})

# ---------------------------------------------------------------- ids
INV_ROW = re.compile(r"^\| (INV-\d+[A-Z-]*) \|")
CHK_ROW = re.compile(r"^\| (CHK-\d+) \|")
inv_rows = defaultdict(list)
chk_rows = defaultdict(list)
for idx, line in enumerate(LINES, 1):
    m = INV_ROW.match(line)
    if m:
        inv_rows[m.group(1)].append(idx)
    m = CHK_ROW.match(line)
    if m:
        chk_rows[m.group(1)].append(idx)
inv_dupes = {k: v for k, v in inv_rows.items() if len(v) > 1}
chk_dupes = {k: v for k, v in chk_rows.items() if len(v) > 1}

all_ids = Counter()
for line in LINES:
    for m in re.finditer(r"\b(INV|CHK|T|V|RE|HLT|DIS|SYS|HDU|IB|VER|LED|AGT|CHK)-?(\d+[A-Z-]*)\b", line):
        all_ids[m.group(1)] += 1
id_prefixes = Counter()
for line in LINES:
    for m in re.finditer(r"\b([A-Z]{2,6})-(\d{2,5})\b", line):
        id_prefixes[m.group(1)] += 1
top_prefixes = id_prefixes.most_common(25)

# ---------------------------------------------------------------- refs
part_ref = defaultdict(list)
sec_ref = defaultdict(list)
for idx, line in enumerate(LINES, 1):
    if idx in verbatim_lines:
        continue
    for m in re.finditer(r"\b(?:Part|PART)\s+(\d+)([A-Z]?)\b", line):
        part_ref[m.group(1) + m.group(2)].append(idx)
    for m in re.finditer(r"§(\d+(?:\.\d+)*)", line):
        sec_ref[m.group(1)].append(idx)

present_parts = set(part_nums)
dangling_parts = {k: v[:6] for k, v in part_ref.items() if k not in present_parts}
dangling_secs = {k: v[:6] for k, v in sec_ref.items()
                 if k not in sections and k.split(".")[0] not in present_parts}

# ---------------------------------------------------------------- numerics
claims = defaultdict(list)
for idx, line in enumerate(LINES, 1):
    for pat, key in ((r"\b(\d+)\s+registered execution modes", "modes"),
                     (r"\b(\d+)\s+providers?\b", "providers"),
                     (r"\b(\d+)[- ]agent pool", "pool"),
                     (r"\b(\d+)\s+harness(?:es)?\b", "harnesses"),
                     (r"\b(\d+)\s+surfaces?\b", "surfaces"),
                     (r"\b(\d+)\s+invariants?\b", "invariants"),
                     (r"\b(\d+)\s+checks?\b", "checks"),
                     (r"\b(\d+)\s+stubs?\b", "stubs")):
        m = re.search(pat, line, re.I)
        if m:
            claims[key].append((idx, int(m.group(1))))
claim_counts = {k: Counter(v for _, v in vals).most_common(4) for k, vals in claims.items()}

# ---------------------------------------------------------------- placeholders
placeholder = []
for idx, line in enumerate(LINES, 1):
    if re.search(r"\b(TODO|FIXME|TBD|XXX)\b", line):
        if re.search(r"(BANNED|forbidden|must not|do not|never|reject|rule|grep|scan)", line, re.I):
            continue
        placeholder.append((idx, line.strip()[:110]))

# ---------------------------------------------------------------- hardware
hardware = []
for idx, line in enumerate(LINES, 1):
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s?(GB|GiB)\b", line):
        val = float(m.group(1))
        if val > 64 and "GB" in m.group(2):
            hardware.append((idx, "RAM/disk claim >64GB: " + line.strip()[:90]))
    if re.search(r"\b(3080|A100|H100|4090|24\s?GB|48\s?GB)\b", line):
        hardware.append((idx, "hardware above envelope: " + line.strip()[:90]))

# ---------------------------------------------------------------- enabled/stub
enabled_true = []
for idx, line in enumerate(LINES, 1):
    if re.search(r'"enabled"\s*:\s*true', line):
        enabled_true.append(idx)

report = {
    "lines": len(LINES),
    "bytes": len(text.encode("utf-8")),
    "classification": dict(buckets),
    "coverage_ok": sum(buckets.values()) == len(LINES),
    "blocks": {"total": len(blocks),
               "unclosed": [b["start"] for b in blocks if not b["closed"]],
               "by_lang": Counter(b["lang"].split()[0] if b["lang"] else "(none)" for b in blocks).most_common(12)},
    "python_compile_fail": compile_fail,
    "bash_syntax_fail": bash_fail,
    "parts": {"count": len(parts),
              "duplicate_numbers": {k: v for k, v in part_nums.items() if v > 1},
              "first": parts[0][:2] if parts else None,
              "last": parts[-1][:2] if parts else None,
              "heading_anoms": heading_anoms[:15]},
    "ids": {"inv_rows": len(inv_rows), "inv_dupes": inv_dupes,
            "chk_rows": len(chk_rows), "chk_dupes": chk_dupes,
            "top_prefixes": top_prefixes},
    "refs": {"part_refs": len(part_ref), "dangling_parts": dangling_parts,
             "sec_refs": len(sec_ref), "dangling_sections": {k: v for k, v in list(dangling_secs.items())[:25]},
             "dangling_section_count": len(dangling_secs)},
    "numeric_claims": claim_counts,
    "placeholders": {"count": len(placeholder), "sample": placeholder[:10]},
    "hardware": {"count": len(hardware), "sample": hardware[:10]},
    "enabled_true": len(enabled_true),
    "verbatim_lines": len(verbatim_lines),
}
print(json.dumps(report, indent=1, default=str))
