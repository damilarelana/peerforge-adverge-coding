#!/usr/bin/env python3
# scripts/build_native.py — Part 365 §365.9.2
"""Write SHA-256 pins for every artifact in native/dist. Deterministic: same bytes
in, same manifest bytes out (sorted keys, LF endings, trailing newline)."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

DIST = Path("native/dist")
MANIFEST = Path("adverge/native/manifest.json")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build() -> dict:
    artifacts = {}
    if DIST.exists():
        for path in sorted(DIST.iterdir()):
            if path.is_file() and path.name != ".gitkeep":
                artifacts[str(path)] = sha256(path)
    return {"abi_version": 1, "artifacts": artifacts,
            "note": "Regenerate with `make manifest` after any native rebuild."}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-manifest", action="store_true")
    args = parser.parse_args()
    manifest = build()
    if args.write_manifest:
        MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print("wrote %s with %d artifacts" % (MANIFEST, len(manifest["artifacts"])))
    else:
        print(json.dumps({"artifacts": len(manifest["artifacts"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
