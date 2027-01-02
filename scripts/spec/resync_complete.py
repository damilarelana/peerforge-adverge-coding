#!/usr/bin/env python3
"""Re-sync the coding specification archive with its live copy.

This repository carries no complete-copy fence table; the two live copies are
``design/specs/peerforge-adverge-v9.10-spec.md`` and its rolling backup
``design/specs/archive/peerforge-adverge-v9.10-spec.md``. They must stay
byte-identical. ``--check`` reports drift and changes nothing; without it the
live copy is written to the archive.

    python3 scripts/spec/resync_complete.py
    python3 scripts/spec/resync_complete.py --check
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]  # repository checkout root
LIVE = ROOT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"
ARCHIVE = ROOT / "design" / "specs" / "archive" / "peerforge-adverge-v9.10-spec.md"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="report drift and exit 1 instead of rewriting")
    args = parser.parse_args(argv)
    if not LIVE.is_file():
        print("FAIL: live specification missing: %s" % LIVE)
        return 1
    live = LIVE.read_bytes()
    archived = ARCHIVE.read_bytes() if ARCHIVE.is_file() else b""
    if live == archived:
        print("carried files: 0   identical: 1   archive synced: 1")
        return 0
    if args.check:
        print("carried files: 0   identical: 0   drifted: 1")
        print("  DRIFT design/specs/archive/peerforge-adverge-v9.10-spec.md")
        return 1
    ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
    ARCHIVE.write_bytes(live)
    print("carried files: 0   identical: 0   rewritten: 1")
    print("  RESYNC design/specs/archive/peerforge-adverge-v9.10-spec.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
