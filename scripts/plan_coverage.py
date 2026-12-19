#!/usr/bin/env python3
"""Account for every archived improvement plan (provenance register + v9.9 coverage).

The specification is normative by Part, not by archive filename. This report
answers a narrower question: for each source plan, is it referenced by name or
the provenance register, or does it have an explicit mapping/disposition? It never claims that
a filename mention is a full line-by-line re-audit.

Run: python3 scripts/plan_coverage.py
Exit 0 only when every plan is referenced or explicitly mapped.
"""
import re
from pathlib import Path

_HERE = Path(__file__).resolve()
ROOT = _HERE.parents[1]
CHECKOUT = next((parent for parent in _HERE.parents
                 if (parent / "design").is_dir() and (parent / "development").is_dir()),
                ROOT)
PLANS = CHECKOUT / "design" / "specs" / "archive" / "improvement-plans"
SPEC = CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.9-spec.md"
OUT = ROOT / "reports" / "PLAN_COVERAGE.md"

# Plans not matched by filename/stem in the spec or the provenance register. Every entry has a
# disposition and a concrete Part/evidence anchor. "SUPERSEDED_VARIANT" means a
# canonical sibling carries the normative content; the variant is provenance.
MAP = {
    "53-harness-bugs-fixing-grok-improvement-plans.md": ("SUPERSEDED_VARIANT", "Part 53 / Part 208", "canonical non-grok harness-bug plan is applied"),
    "53-harness-bugs-fixing-improvement-plans.md": ("APPLIED", "Part 53 / Part 208", "harness bug fixes and verification path"),
    "6-step-continuity-addendum-improvement-plans.md": ("APPLIED", "Parts 211-213", "continuity addendum A/B"),
    "6-step-continuity-improvement-plans.md": ("APPLIED", "Parts 211-213", "six-step ritual and validator"),
    "RSI-top_Anti-FOMO_Anti-BLOAT_Implementation_Plan_v9.9.docx": ("APPLIED", "Part 343", "FAF-LINEAGE/RETRIEVE/COLLAPSE, INV-5000..5019"),
    "autoresearch-ui-improvement-plans.md": ("APPLIED", "Part 205", "Project Cockpit / iterative improvement dashboard"),
    "blindspot-improvement-plans.md": ("APPLIED", "Part 202", "blind-spot intelligence and gap mapping"),
    "buehler-swarm-world-grok-improvement-plans.md": ("SUPERSEDED_VARIANT", "Part 144", "canonical swarm-world plan is applied"),
    "buehler-swarm-world-improvement-plans.md": ("APPLIED", "Part 144", "swarm graph five-phase assembly"),
    "deepseek-infer-improvement-plans.md": ("APPLIED", "Part 199", "local inference / llama.cpp replacement"),
    "dense-metrics-improvement-plans.md": ("APPLIED", "Part 346 / Part 341", "dense metric zones and KPI cards"),
    "devinagent-improvement-plans.md": ("APPLIED", "Part 3.1.1", "devin harness in the canonical pool"),
    "feature-table-update-improvement-plans.md": ("APPLIED", "banner + docs/FEATURE_OVERVIEW_v98.md", "v9.9 delta and feature table"),
    "fork-and-flush-improvement-plans.md": ("APPLIED", "Part 326", "stagnation-gated fork-and-flush"),
    "git-swarm-improvement-plans.md": ("APPLIED (RESIDUAL)", "Part 344", "informed_by ancestry and compounding telemetry; homogeneous-worker and nomination proposals rejected"),
    "gui-dshplugin-improvement-plans.md": ("APPLIED", "Part 307.1 / Part 341", "Cordis plugin contract and shell packaging"),
    "jev-engineering-grok-improvement-plans.md": ("SUPERSEDED_VARIANT", "Parts 230-233", "canonical JEV plan is applied"),
    "jev-engineering-improvement-plans.md": ("APPLIED", "Parts 230-233", "JEV-native architecture and engineering"),
    "jev-improvement-plans.md": ("APPLIED", "Parts 230-233", "JEV-native architecture and engineering"),
    "jev-further-one-improvement-plans.md": ("APPLIED", "Parts 230-233", "JEV follow-on pass"),
    "jev-further-two-improvement-plans.md": ("APPLIED", "Parts 230-233", "JEV follow-on pass"),
    "jev-tmem-one-improvement-plans.md": ("APPLIED", "Parts 230-233 / Part 221", "tiered memory and JEV"),
    "jev-tmem-two-improvement-plans.md": ("APPLIED", "Parts 230-233 / Part 221", "tiered memory and JEV"),
    "lauren-tan-traceability-grok-improvement-plans.md": ("SUPERSEDED_VARIANT", "Part 274", "canonical evidence/trust plan is applied"),
    "lauren-tan-traceability-improvement-plans.md": ("APPLIED", "Part 274", "Trust Curve, evidence chain, playbooks"),
    "lean-tweaks-grok-improvement-plans.md": ("SUPERSEDED_VARIANT", "Part 51", "canonical lean/proof plan is applied"),
    "lean-tweaks-improvement-plans.md": ("APPLIED", "Part 51", "formal proof ensemble"),
    "llamacpp-improvement-plans.md": ("APPLIED", "Part 199", "llama.cpp local inference"),
    "load-bearing-jevfix-grok-improvement-plans.md": ("SUPERSEDED_VARIANT", "Parts 230-233", "canonical load-bearing JEV fix is applied"),
    "load-bearing-jevfix-improvement-plans.md": ("APPLIED", "Parts 230-233", "load-bearing JEV fixes"),
    "magero-improvement-plans.md": ("APPLIED", "Part 204", "Magero improvement plan"),
    "meta-of-meta-improvement-plans.md": ("APPLIED", "Part 325", "goal-alignment / on-track sentinel"),
    "no-bloat-grok-improvement-plans.md": ("SUPERSEDED_VARIANT", "Part 248 / Part 343", "canonical anti-BLOAT plan is applied"),
    "no-bloat-improvement-plans.md": ("APPLIED", "Part 248 / Part 343", "anti-FOMO rejection register"),
    "pattern-observatory-improvement-plans.md": ("APPLIED", "Part 200", "Pattern Observatory"),
    "rankevolve-improvement-plans.md": ("APPLIED", "Part 318", "RankEvolve unique deltas"),
    "recursive-attribution-improvement-plans.md": ("APPLIED", "Part 345", "evidence-bounded execution + recursive attribution"),
    "regularized-rsi-grok-improvement-plans.md": ("SUPERSEDED_VARIANT", "Parts 50 / 326", "canonical regularized-RSI plan is applied"),
    "regularized-rsi-improvement-plans.md": ("APPLIED", "Parts 50 / 326", "regularized RSI and fork-and-flush"),
    "rsi-loop-sentinel-improvement-plans.md": ("APPLIED", "Part 326", "RSI loop sentinel / basin escape"),
    "rsi-top-improvement-plans.md": ("APPLIED", "Part 343", "RSI-top adoption"),
    "smartMAS-improvement-plans.md": ("APPLIED", "Part 343", "ScaleMAS / substrate-centric adoption"),
    "superconsolidated-improvement-plans(24-27-Sept).md": ("APPLIED", "Parts 234+", "capstone and engineering hygiene"),
    "system-one-and-infra-guard-grok-improvement-plans.md": ("SUPERSEDED_VARIANT", "Parts 230-233", "canonical system-one/infra-guard plan is applied"),
    "system-one-and-infra-guard-improvement-plans.md": ("APPLIED", "Parts 230-233", "system-one / infra guard"),
    "uber-redlining-improvement-plans.md": ("APPLIED", "Part 344", "hybrid guardrails + time-weighted compounding"),
}


def main() -> int:
    spec = SPEC.read_text(encoding="utf-8")
    provenance_path = ROOT / "reports" / "PLAN_PROVENANCE.md"
    part77 = provenance_path.read_text(encoding="utf-8") if provenance_path.is_file() else ""
    plans = sorted(p.name for p in PLANS.iterdir() if p.is_file() and p.suffix.lower() in (".md", ".docx"))
    rows = []
    missing = []
    for name in plans:
        stem = Path(name).stem
        referenced = name in spec or stem in spec or name in part77 or stem in part77
        if referenced:
            rows.append((name, "REFERENCED", "spec text or provenance register", "filename/stem match"))
        elif name in MAP:
            disposition, anchor, reason = MAP[name]
            rows.append((name, disposition, anchor, reason))
        else:
            missing.append(name)
            rows.append((name, "UNACCOUNTED", "—", "no mapping"))

    lines = [
        "# Improvement-plan coverage ledger",
        "",
        "Generated by `scripts/plan_coverage.py`. This report accounts for every",
        "top-level archive plan. A filename match means the plan is named in the",
        "specification or in the provenance register. The plans not named by",
        "filename are mapped below to the Part that carries their normative content,",
        "or are marked as a superseded variant.",
        "",
        "- Total top-level plans: **%d**" % len(plans),
        "- Referenced by filename/stem or provenance register: **%d**" % sum(1 for r in rows if r[1] == "REFERENCED"),
        "- Explicitly mapped/superseded: **%d**" % sum(1 for r in rows if r[1] != "REFERENCED" and r[1] != "UNACCOUNTED"),
        "- Unaccounted: **%d**" % len(missing),
        "- Item-level ledger: `reports/PLAN_ITEM_AUDIT.csv` (every heading, bullet, table row, and code/file declaration; see its own summary for ANCHORED/REVIEW/UNANCHORED counts)",
        "",
        "| Plan | Disposition | Anchor | Evidence / reason |",
        "|---|---|---|---|",
    ]
    for name, disposition, anchor, reason in rows:
        lines.append("| `%s` | %s | %s | %s |" % (name, disposition, anchor, reason))
    if missing:
        lines += ["", "## Unaccounted", ""] + ["- `%s`" % m for m in missing]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", OUT)
    print("total", len(plans), "referenced", sum(1 for r in rows if r[1] == "REFERENCED"),
          "mapped", sum(1 for r in rows if r[1] != "REFERENCED" and r[1] != "UNACCOUNTED"),
          "unaccounted", len(missing))
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
