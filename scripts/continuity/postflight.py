#!/usr/bin/env python3
"""
scripts/continuity/postflight.py — Post-edit validation.

Steps (Part 4, six-step ritual):
  1. regenerate traceability + all six diagram styles
  2. recompute FOUNDATIONS/hash.txt and spec_digest.txt
  3. run the validator (16 fail-closed checks)
  4. mark the change's FID as POSTFLIGHT-complete

Fails closed: any step that exits non-zero aborts the rest.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
FOUND = REPO / "FOUNDATIONS"


def _run(label, args) -> int:
    print(f"[postflight] {label} ...")
    rc = subprocess.call(args)
    if rc != 0:
        print(f"ERROR: {label} failed (exit {rc})", file=sys.stderr)
    return rc


def _mark_fid(change_id: str) -> int:
    fid_path = FOUND / "changes" / f"{change_id}.json"
    if not fid_path.exists():
        return 0  # not every change is declared with a FID; postflight still validates
    try:
        fid = json.loads(fid_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"ERROR: cannot parse {fid_path}: {e}", file=sys.stderr)
        return 1
    done = list(fid.get("phases_completed") or [])
    for phase in ("READ", "PREFLIGHT", "DECLARE", "EDIT", "POSTFLIGHT"):
        if phase not in done:
            done.append(phase)
    remaining = [p for p in fid.get("phases_remaining") or [] if p != "POSTFLIGHT"]
    fid["phases_completed"] = done
    fid["phases_remaining"] = remaining
    fid["postflight_at"] = time.time()
    fid_path.write_text(json.dumps(fid, indent=2) + "\n", encoding="utf-8")
    return 0


def main(change_id: str) -> int:
    if not (FOUND / "pending" / f"{change_id}.yaml").exists() and \
            not (FOUND / "changes" / f"{change_id}.json").exists():
        print(f"ERROR: no pending declaration or FID for {change_id}",
              file=sys.stderr)
        return 1

    if _run("regenerate", [sys.executable, str(HERE / "regenerate.py")]) != 0:
        return 1
    if _run("recompute hash", [sys.executable, str(HERE / "_recompute_hash.py")]) != 0:
        return 1
    if _run("validate", [sys.executable, str(HERE / "validate_spec.py")]) != 0:
        return 1
    if _mark_fid(change_id) != 0:
        return 1

    print(f"\nPostflight for {change_id} complete.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: postflight.py <change_id>", file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
