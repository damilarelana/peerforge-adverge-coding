#!/usr/bin/env python3
"""Keep the coding shell's type block identical to the shared token file.

Coding cannot ship `gui/frontend/shell/pf-tokens.css` because PART 380 closes
the frontend inventory at 33 files. The canonical source therefore lives outside
the inventory at ``gui/tokens/pf-tokens.css`` (byte-identical to the
``pf-tokens.css`` the other four applications ship) and this command injects it
between two markers in ``shell.css``.

    python3 scripts/sync_type_scale.py          # rewrite the block
    python3 scripts/sync_type_scale.py --check  # exit 1 on drift

The check is also a test: a hand-edited value or a stale copy fails the gate.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "gui/tokens/pf-tokens.css"
TARGET = ROOT / "gui/frontend/shell/shell.css"
BEGIN = "/* BEGIN CANONICAL-TYPE-SCALE v1 — generated from gui/tokens/pf-tokens.css */"
END = "/* END CANONICAL-TYPE-SCALE v1 */"


def render(existing: str, block: str) -> str:
    start = existing.find(BEGIN)
    end = existing.find(END)
    if start < 0 or end < start:
        raise SystemExit("shell.css is missing the CANONICAL-TYPE-SCALE markers")
    end += len(END)
    return existing[:start] + BEGIN + "\n" + block + END + existing[end:]


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    block = SOURCE.read_text(encoding="utf-8")
    existing = TARGET.read_text(encoding="utf-8")
    updated = render(existing, block)
    if "--check" in argv:
        if updated != existing:
            print("type scale drift: run scripts/sync_type_scale.py")
            return 1
        print("type scale: identical")
        return 0
    TARGET.write_text(updated, encoding="utf-8")
    print("type scale: wrote %s -> %s" % (SOURCE, TARGET))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
