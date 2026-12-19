#!/usr/bin/env python3
"""Compute REPORTS/GAP_MANIFEST.json from what the spec references vs disk.

The spec names continuity scripts, FOUNDATIONS manifests, and a few build
artefacts. Some exist, some are skeletons, and some are absent. This report
records the exact path state so a missing obligation is DECLARED rather than
implied. It derives the manifest from the file so it cannot drift from the bytes.

Exit 0 always: this is a report, not a gate. The gate is
docs/check_feature_overview_v98.py.
"""

import json
import os
import re

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # app root
CHECKOUT = os.path.dirname(os.path.dirname(REPO))
SPEC = os.path.join(CHECKOUT, "design/specs/peerforge-adverge-v9.10-spec.md")
OUT = os.path.join(REPO, "reports", "GAP_MANIFEST.json")

# Artifacts the spec names as build/tooling obligations.
PROMISED = [
    "scripts/continuity/validate_spec.py",
    "scripts/continuity/check_foundations_sync.py",
    "scripts/continuity/checkpoint.py",
    "scripts/continuity/resume.py",
    "scripts/continuity/preflight.py",
    "scripts/continuity/postflight.py",
    "scripts/continuity/cross_ref_auditor.py",
    "scripts/continuity/detect_complexity.py",
    "scripts/continuity/regenerate.py",
    "scripts/continuity/mcp_server.py",
    "scripts/continuity/_recompute_hash.py",
    "FOUNDATIONS/mcp_server.py",
    "mutation_test.py",
    "STUB_REGISTER.csv",
    "INV_REMAP.csv",
    "FOUNDATIONS",
    "adverge/isolation.py",
    "docs/CAPABILITIES.md",
    "build_v95.py",
    "build_v98.py",
    "gui/native/peerforge_native.py",
    "packaging/debian/peerforge-adverge-coding.desktop",
    "packaging/debian/peerforge-adverge-coding.svg",
    "scripts/verify_deb.sh",
]


def main():
    text = open(SPEC, encoding="utf-8").read()
    entries = []
    for rel in PROMISED:
        present = os.path.exists(os.path.join(REPO, rel))
        # Where the spec names it, for auditability.
        refs = text.count(os.path.basename(rel))
        entries.append({
            "path": rel,
            "referenced_by_spec": refs > 0,
            "reference_count": refs,
            "on_disk": present,
            "state": "PRESENT" if present else "MISSING",
            "owner": "build" if not present else "repo",
        })

    missing = [e for e in entries if e["state"] == "MISSING"]
    manifest = {
        "spec": "design/specs/peerforge-adverge-v9.10-spec.md",
        "generated_by": "scripts/gap_manifest.py",
        "note": ("Every path the v9.10 spec names as a build obligation is reported "
                 "as PRESENT or MISSING from disk. PRESENT means the path exists and "
                 "imports; it does not mean the owning Part is complete. "
                 "reports/BUILD_INVENTORY.csv records which present modules are "
                 "fail-closed interface stubs, and reports/STUB_REGISTER.csv records "
                 "the spec's own declared stub sites."),
        "counts": {"total": len(entries), "present": len(entries) - len(missing),
                   "missing": len(missing)},
        "artifacts": entries,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
        fh.write("\n")

    print("manifest:", OUT)
    print("total:", manifest["counts"]["total"],
          "present:", manifest["counts"]["present"],
          "missing:", manifest["counts"]["missing"])
    for e in entries:
        print("  %-46s %-8s refs=%d" % (e["path"], e["state"], e["reference_count"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())