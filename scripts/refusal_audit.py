#!/usr/bin/env python3
"""Audit coding's verification refusals (COD-08).

A refusal is the run deciding not to call a patch verified. Some of those decisions
are about the code (`verification_failed`, `proof_required`) and can be wrong; some
are about the machine (`toolchain_missing`, `oracle_timeout`) and cannot. The rate is
computed only from reviewed rows: a set with no review is `null` with `unreviewed`
counted, never `0.0`, because "nobody looked" and "none were wrong" are different
facts.

    python3 scripts/refusal_audit.py tasks/* --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adverge.verification import refusals  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task_dirs", nargs="*", default=["tasks"])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    dirs = []
    for raw in args.task_dirs:
        path = Path(raw)
        if path.is_dir() and any(path.glob("refusals.jsonl")):
            dirs.append(path)
        elif path.is_dir():
            dirs.extend(sorted(child for child in path.iterdir()
                               if child.is_dir() and any(child.glob("refusals.jsonl"))))
    report = refusals.audit(dirs)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        rate = report.get("false_refusal_rate")
        stated = "not measured (%d unreviewed)" % report["unreviewed"] \
            if rate is None else "%.2f" % rate
        print("verification refusals: %d · reviewed: %d · wrong: %d · false-refusal rate: %s"
              % (report["refusals"], report["reviewed"], report["wrong"], stated))
        for code, count in (report.get("by_code") or {}).items():
            print("  %-24s %d" % (code, count))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
