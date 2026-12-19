#!/usr/bin/env python3
"""Emit and replay coding's lesson recurrence searches (COD-09 / SHR-05).

    python3 scripts/lesson_recurrence.py --emit     # from MEMORY_INDEX.yaml
    python3 scripts/lesson_recurrence.py --check    # replay every recorded spec
    python3 scripts/lesson_recurrence.py --add --evidence "    if x: y()"

`--check` exits 1 on a recurrence, a broken spec or a missing test node, and exits 0
on `INFO (nothing_searchable)`. Nothing to search is not a pass.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adverge.memory import lesson_recurrence as LR  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--add", action="store_true")
    parser.add_argument("--evidence", action="append", default=[])
    parser.add_argument("--test", default="")
    parser.add_argument("--id", default="")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--searches", default="")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    path = Path(args.searches) if args.searches else ROOT / LR.SEARCHES

    if args.add:
        ident = args.id or LR.content_sha(args.evidence)
        row = LR.lesson_row(ident, args.evidence, args.test or None)
        if row is None:
            print("refused: no_recurrence_spec", file=sys.stderr)
            return 2
        # A lesson's evidence is the line that was **removed**. If the same line is
        # still in the tree, the record points at a guard or is premature, and the row
        # would fail its own replay the moment it is written.
        present = LR.replay(Path(args.root), [row])
        if present["matches"]:
            for match in present["matches"]:
                for hit in match["files"]:
                    print("refused: evidence_present in %s (%s)"
                          % (hit["file"],
                             ", ".join(str(number) for number in hit["lines"][:5])),
                          file=sys.stderr)
            print("refused: evidence_present", file=sys.stderr)
            return 2
        LR.emit([row], path)
        print(json.dumps(row, indent=2, sort_keys=True))
        return 0

    if args.emit:
        rows = LR.rows_from_index(Path(args.root))
        written = LR.emit(rows, path)
        print("index entries: %d · rows written: %d" % (len(rows), written))
        for row in rows:
            print("  %s %-5s %s" % (row["lesson_id"], row["scope"],
                                    row["reason"] or row["pattern"][:44]))
        return 0

    result = LR.replay(Path(args.root), LR.read(path))
    if args.json:
        print(json.dumps(dict(result, verdict=LR.verdict(result)), indent=2,
                         sort_keys=True))
    else:
        print(LR.render(result))
    return 1 if LR.verdict(result)["status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
