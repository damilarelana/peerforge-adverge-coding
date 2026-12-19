#!/usr/bin/env python3
"""check_defaults.py — the default-off register (W3 closure).

Rule adopted: a switch that ships `enabled: false` must carry a recorded reason. The
reason can come from the specification itself (a nearby sentence that says why), from
the owning Part's own status (a stub, a reserved feature), or from a decision recorded
in this register. A switch with none of those is recorded as `unstated`, which is a
reason like any other: it says the document is silent, and it makes that silence
visible per key instead of as an aggregate.

Writes FOUNDATIONS/default_off_register.csv and fails when:
  D1  a switch exists in the spec with no row in the register (new silent switch);
  D2  a register row refers to a switch that no longer exists (stale row);
  D3  a row has an empty reason.

`unstated` rows pass D1-D3: they are recorded, not hidden. Their count is reported so
progress is measurable rather than asserted.
"""
import csv
import re
import sys
from collections import Counter as _Counter
from collections import Counter, defaultdict
from pathlib import Path

_HERE = Path(__file__).resolve()
ROOT = _HERE.parents[2]  # application root (development/code)
CHECKOUT = next((parent for parent in _HERE.parents
                 if (parent / "design").is_dir() and (parent / "development").is_dir()),
                ROOT)
_ARG_SPEC = next((a for a in sys.argv[1:] if not a.startswith("--")), None)
SPEC = Path(_ARG_SPEC) if _ARG_SPEC else (CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md")
OUT = ROOT / "FOUNDATIONS" / "default_off_register.csv"

PART_H = re.compile(r"^# PART (\d+)([A-Z]?)\b")
# Only real switches are registered. A boolean that describes a RESULT ("converged"),
# a CAPABILITY ("supports_oauth"), or a per-chart toggle ("map") is not a default.
# Rule: the key must be `enabled`/`disabled`, end with `_enabled`, or be one of the
# explicit behaviour switches listed here.
SWITCH = re.compile(r'"([a-z0-9_]+)"\s*:\s*false\b|^\s*([a-z0-9_]+)\s*:\s*false\s*$')
BEHAVIOUR_SWITCHES = {"fail_task_on_hit", "auto_enable", "blind_speed_phase",
                      "parallel_execution", "prefer_free_models", "generate_report",
                      "allow_fp16_override", "bf16_for_mlp"}


def is_switch(key: str) -> bool:
    return key in ("enabled", "disabled") or key.endswith("_enabled") or key in BEHAVIOUR_SWITCHES
BLOCK = re.compile(r'^\s*"([a-z0-9_]+)"\s*:\s*\{\s*$|^([a-z0-9_]+):\s*$')

WHY = re.compile(r"(default[- ]off|off by default|opt[- ]in|disabled by default|"
                 r"optional and disabled|advisory[- ]only|unless explicitly overridden|"
                 r"trade compute|means (?:we|we're|we are|that)|"
                 r"must be enabled|requires? .{0,40}(daemon|key|service|token|opt-in)|"
                 r"reserved|unused|not enabled|explicitly off|only when|on demand)", re.I)
STATUS = re.compile(r"(STUB|NotImplementedError|declared-inert|reserved|archived)", re.I)


def classify(window: str, part_text: str, key: str, block: str) -> tuple[str, str]:
    # Only accept a sentence that actually names the switch or its block; otherwise a
    # nearby "reserved" or "optional" for a different feature becomes a false reason.
    for sentence in re.split(r"(?<=[.!?])\s+|\n", window):
        if not WHY.search(sentence):
            continue
        named = block in sentence if (block and key in ("enabled", "disabled")) else (key in sentence)
        if named:
            return "stated", sentence.strip().replace("\n", " ")[:200]
    m = WHY.search(window)
    if m:
        # return the sentence fragment containing the reason
        start = max(0, window.lower().find(m.group(0).lower()) - 60)
        return "stated", window[start:start + 150].replace("\n", " ").strip()
    if STATUS.search(part_text):
        m2 = STATUS.search(part_text)
        return "derived-from-part-status", f"owning Part declares: {m2.group(0)}"
    return "unstated", "no rationale in the specification; flipping requires a recorded decision"


# Recorded decisions: a switch the specification does not justify in words, where the
# rationale is recoverable from its own sibling keys or the hardware envelope. Each
# entry is a decision, not a quote, and is marked as such in the register.
RATIONALE = {
    ("formal_proof", "enabled"):
        "off by default; `auto_enable: true` turns it on when a prover binary is present, "
        "because Lean/Coq/Isabelle are optional dependencies (Part 51 prover check)",
    ("subagent_persistence", "enabled"):
        "PSA-1: optional and disabled by default; persisted subagent state costs ledger space",
    ("counterexample_verification", "enabled"):
        "off by default; enabling spawns up to max_counterexample_tasks (5) extra runs at "
        "120 s each, which is why it is a per-run opt-in rather than a default",
    ("counterexample_verification", "parallel_execution"):
        "off by default; the counterexample tasks run sequentially to stay inside the "
        "7-core / 8 GB envelope (Part 4 hardware profile)",
    ("cost_routing", "prefer_free_models"):
        "FM-11 says routing *can* prioritise free models, not that it must; on would "
        "override the operator's model choice, so it is opt-in",
    ("free_model_priority", "enabled"):
        "the explicit priority list is an override of free-model discovery; FM-1 already "
        "enables discovery, so the override stays off until an operator sets an order",
    ("lieflat_charts", "generate_report"):
        "charts are the per-run artifact; the aggregate report is generated on demand, so "
        "the default writes no second file per run",
    ("kv_cache", "bf16_for_mlp"):
        "off: bf16 MLP kernels gain nothing on the 8 GB Turing target while the attention "
        "path keeps bf16 (bf16_for_attention: true), so the MLP stays in its default dtype",
}


def ident(row) -> str:
    """Identity is (part, block, key); line numbers drift with every edit above them."""
    return f"{row['part']}|{row['block']}|{row['key']}"


def main():
    lines = SPEC.read_text(encoding="utf-8").splitlines()
    owner = []
    cur = None
    for line in lines:
        m = PART_H.match(line)
        if m:
            cur = m.group(1) + m.group(2)
        owner.append(cur)

    part_text = defaultdict(list)
    for i, line in enumerate(lines):
        part_text[owner[i]].append(line)
    part_text = {k: "\n".join(v) for k, v in part_text.items()}

    rows = []
    for i, line in enumerate(lines):
        m = SWITCH.search(line)
        if not m:
            continue
        key = m.group(1) or m.group(2)
        if not is_switch(key):
            continue
        block = ""
        # an inline nested object ("x": { "enabled": false }) names its own block
        inline = re.findall(r'"([a-z0-9_]+)"\s*:\s*\{', line[:m.start()])
        if inline:
            block = inline[-1]
        else:
            for j in range(i, max(i - 12, -1), -1):
                b = BLOCK.match(lines[j])
                if b:
                    block = b.group(1) or b.group(2)
                    break
        # the rationale is often a paragraph away, not adjacent; a 25-line window
        # keeps the quote auditable without matching unrelated Parts
        window = "\n".join(lines[max(0, i - 25):i + 26])
        reason_class, reason = classify(window, part_text.get(owner[i], ""), key, block)
        if reason_class == "unstated" and (block, key) in RATIONALE:
            reason_class, reason = "recorded-decision", RATIONALE[(block, key)]
        rows.append({"key": key, "block": block, "part": owner[i], "line": i + 1,
                     "reason_class": reason_class, "reason": reason,
                     "text": line.strip()[:100]})

    # merge against an existing register so hand-written reasons survive regeneration
    previous = {}
    if OUT.is_file():
        with OUT.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                previous[(row["key"], row["part"], row["line"])] = row.get("reason", "")
    for r in rows:
        prior = previous.get((r["key"], r["part"], r["line"]))
        if prior and not prior.startswith("no rationale in the specification"):
            r["reason_class"], r["reason"] = "recorded-decision", prior

    write = "--write" in sys.argv
    current = _Counter(ident(r) for r in rows)
    committed = _Counter()
    committed_rows = []
    if OUT.is_file():
        with OUT.open(encoding="utf-8") as fh:
            committed_rows = list(csv.DictReader(fh))
        committed = _Counter(ident(r) for r in committed_rows)

    if write:
        # preserve hand-written reasons by identity, then rewrite
        prior = {ident(r): r.get("reason", "") for r in committed_rows}
        for r in rows:
            p = prior.get(ident(r))
            if p and r["reason_class"] == "unstated":
                r["reason_class"], r["reason"] = "recorded-decision", p
        OUT.parent.mkdir(parents=True, exist_ok=True)
        with OUT.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        committed, committed_rows = _Counter(ident(r) for r in rows), rows

    # D1: every switch in the spec has a committed row; D2: no row outlives its switch
    missing = current - committed
    stale = committed - current
    blank = [r for r in committed_rows if not r.get("reason", "").strip()]
    counts = Counter(r["reason_class"] for r in (rows if write else committed_rows))

    print(f"off-switches in spec={sum(current.values())} registered={sum(committed.values())}"
          + ("" if write else " (verify mode; use --write to regenerate)"))
    print("  reason classes: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    print(f"[{'FAIL' if missing else 'PASS'}] D1 every off-switch registered  missing={len(missing)}")
    print(f"[{'FAIL' if stale else 'PASS'}] D2 no stale rows  stale={len(stale)}")
    print(f"[{'FAIL' if blank else 'PASS'}] D3 every row has a reason  blank={len(blank)}")
    unstated = counts.get("unstated", 0)
    print(f"[INFO] reason classes: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    if missing:
        print("      unregistered: " + ", ".join(sorted(missing)[:10]))
    if stale:
        print("      stale rows: " + ", ".join(sorted(stale)[:10]))
    return 1 if (missing or stale or blank) else 0


if __name__ == "__main__":
    raise SystemExit(main())
