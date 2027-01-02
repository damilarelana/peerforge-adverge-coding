#!/usr/bin/env python3
# scripts/verify_native.py — Part 365 §365.9.3
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from adverge.native.loader import verify_artifacts  # noqa: E402


def main() -> int:
    report = verify_artifacts()
    print("verified %d artifacts, ok=%s" % (report["checked"], report["ok"]))
    for failure in report["failed"]:
        print("  FAIL:", failure)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
