#!/usr/bin/env python3
"""Measure patch necessity between two trees (COD-04).

    python3 scripts/patch_necessity.py --before <dir> --after <dir> \\
        --oracle "python -m pytest -q" [--json] [--limit 120]

The oracle is a shell command run inside a temporary copy of the `after` tree with
one unit reverted; exit 0 means "accepted". It is run once per unit, so a change
with 200 units is 200 runs — `--limit` samples and says so.

Exit 0 when a measurement was produced, 1 when it could not be made. `NPcode` is
reported, never gated: the study's point is that minimality does not track
resolution, so a threshold here would be a false gate.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adverge.verification import necessity as N  # noqa: E402


def _oracle_for(command: str, base: Path):
    """An oracle that materialises a mapping into a temp copy and runs `command`."""
    def oracle(files) -> bool:
        with tempfile.TemporaryDirectory(prefix="pf-necessity-") as tmp:
            target = Path(tmp) / "tree"
            shutil.copytree(base, target)
            for relative, text in files.items():
                path = target / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
            proc = subprocess.run(command, cwd=str(target), shell=True,
                                  capture_output=True, text=True, timeout=900)
            return proc.returncode == 0
    return oracle


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--oracle", required=True,
                        help="shell command; exit 0 means the tree is accepted")
    parser.add_argument("--limit", type=int, default=N.MAX_UNITS)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if not args.before.is_dir() or not args.after.is_dir():
        print("cannot measure: both trees must be directories")
        return 1
    before = N.files_of(args.before)
    after = N.files_of(args.after)
    if not before and not after:
        print("cannot measure: no files to compare")
        return 1
    report = N.measure(before, after, _oracle_for(args.oracle, args.after),
                       limit=args.limit)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("%s: %d unit(s), %d graded, NPcode=%s"
              % (report["necessity_state"], report["units"], report["graded"],
                 report["npcode"]))
        print("  extra edits: %s" % (report["extra_edits"] or "none"))
        for row in report["rows"]:
            if row["verdict"] != N.UNNEEDED:
                continue
            print("  unneeded: %s:%s (%s)" % (row["path"], row["start"],
                                              row["change"]))
        for limit in report["declared_limits"]:
            print("  limit: %s" % limit)
    return 0 if report["necessity_state"] == "measured" else 1


if __name__ == "__main__":
    raise SystemExit(main())
