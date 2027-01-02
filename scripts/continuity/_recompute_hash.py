#!/usr/bin/env python3
"""
scripts/continuity/_recompute_hash.py — Recompute both manifest digests.

Writes:
  FOUNDATIONS/hash.txt         SHA-256 over the deterministic FOUNDATIONS tree
                               (path bytes + content bytes, sorted, excluding
                               hash.txt and the two volatile ledgers)
  FOUNDATIONS/spec_digest.txt  SHA-256 over the specification bytes, which is
                               what validator check 1 (drift) compares.

Why two digests: check 1 must answer "did the spec change since FOUNDATIONS was
regenerated?". That is a content question, not an mtime question — `git
checkout` does not preserve mtimes, so an mtime check produces false positives
on a clean clone and false negatives within one filesystem timestamp tick.
"""
import hashlib
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
REPO = _HERE.parents[2]  # application root (development/code)
CHECKOUT = next((parent for parent in _HERE.parents
                 if (parent / "design").is_dir() and (parent / "development").is_dir()),
                REPO)
FOUND = REPO / "FOUNDATIONS"
SPEC = Path(sys.argv[1]) if len(sys.argv) > 1 else (
    CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md")

# Volatile by construction: hash.txt cannot hash itself; the work-in-progress
# area is checkpoint scratch space and changes on every checkpoint.
EXCLUDE_NAMES = {"hash.txt", ".lock"}
EXCLUDE_PREFIXES = ("work-in-progress",)


def _excluded(rel: Path) -> bool:
    if rel.name in EXCLUDE_NAMES:
        return True
    return any(part in EXCLUDE_PREFIXES for part in rel.parts)


def foundations_hash() -> str:
    h = hashlib.sha256()
    for p in sorted(FOUND.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(FOUND)
        if _excluded(rel):
            continue
        h.update(str(rel).encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def main() -> int:
    if not FOUND.exists():
        print("ERROR: FOUNDATIONS/ is missing", file=sys.stderr)
        return 1
    if not SPEC.exists():
        print(f"ERROR: spec is missing at {SPEC}", file=sys.stderr)
        return 1

    # spec_digest is inside the hashed tree, so write it first: hashing before
    # writing made the recorded hash describe the PREVIOUS digest, and the very
    # next validator run reported a mismatch on a legitimate regeneration.
    sh = hashlib.sha256(SPEC.read_bytes()).hexdigest()
    (FOUND / "spec_digest.txt").write_text(sh + "\n", encoding="utf-8")

    fh = foundations_hash()
    (FOUND / "hash.txt").write_text(fh + "\n", encoding="utf-8")

    print(f"FOUNDATIONS hash : {fh}")
    print(f"spec digest      : {sh}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
