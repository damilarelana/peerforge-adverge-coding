#!/usr/bin/env python3
"""Write or check the control-plane manifest (PART 407).

Absolute path:
    /opt/peerforge

The manifest is the list of files that decide what *trusted* means in this
repository — the policy module, the stage runner, the CLI spawn path, the prompt
builders, the registry and the tests that pin their contract. A harness runs as the
same user as the runner, so it can edit any of them. A stage compares each file
with the digest the manifest records, and the manifest itself with its copy at
`HEAD`; the two comparisons together are what make an edited gate refuse the
next dispatch instead of judging it.

Usage:
    python3 scripts/control_plane_manifest.py --write    # after a deliberate edit
    python3 scripts/control_plane_manifest.py --check    # exit 0 when intact
    python3 scripts/control_plane_manifest.py            # report only
    python3 scripts/control_plane_manifest.py --write --payload-root DIR
                                                         # seal a staged package

`--write` is a deliberate act: it must be run *after* the change is committed,
because the manifest is anchored to `HEAD`. Writing before committing produces a
manifest that the next run reports as `differ from HEAD`, which is exactly the
refusal this file exists to make.

`--payload-root` is the packaging seam. A .deb does not ship the repository's
tests, and its scrub rewrites build-host paths in the bytes of the files it does
ship, so a manifest copied from the checkout describes files the installed tree
never had and digests it does not have. The payload writer seals the *staged*
bytes and declares the trust files the package does not ship under `excluded`:
the installed verifier then checks the whole declaration instead of reporting
the tests missing.

Stdlib only; no network.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PART = "407"
GENERATED_BY = "scripts/control_plane_manifest.py"


def _policy():
    from adverge.integrity import harness_trust
    return harness_trust


def build() -> Dict[str, Any]:
    """The manifest payload, refusing to seal a file that cannot be read."""
    ht = _policy()
    files = ht.control_plane_snapshot(ROOT)
    unreadable = sorted(rel for rel, digest in files.items() if not digest)
    if unreadable:
        raise SystemExit("FAIL: cannot read %s; refusing to write a manifest that "
                         "seals nothing for them" % ", ".join(unreadable))
    return {"part": PART, "generated_by": GENERATED_BY, "files": files}


def build_payload(root: Path) -> Dict[str, Any]:
    """The manifest for a *staged package root*, measured from its own bytes.

    Two differences from :func:`build`, both required by what the package is:

    * a file that is not staged is not missing — it is a trust file the .deb
      does not ship (its tests stay in the checkout), so it is declared under
      `excluded` and the verifier stops reporting it missing;
    * every digest comes from the staged file, after the build's portability
      scrub rewrote it, so the manifest describes the bytes that actually ship.
    """
    ht = _policy()
    files: Dict[str, str] = {}
    excluded: List[str] = []
    for rel in ht.CONTROL_PLANE_CODE:
        digest = ht.file_digest(Path(root) / rel)
        if digest:
            files[rel] = digest
        else:
            excluded.append(rel)
    if not files:
        raise SystemExit("FAIL: %s contains no control-plane file; refusing to "
                         "write an empty payload manifest" % root)
    return {"part": PART, "generated_by": GENERATED_BY, "scope": "payload",
            "files": files, "excluded": excluded}


def _seal(target: Path, payload: Dict[str, Any]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    handle, tmp = tempfile.mkstemp(dir=str(target.parent), prefix=".control-plane-")
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, target)
    # `mkstemp` creates 0600; the manifest is a shipped, readable file.
    os.chmod(target, 0o644)


def write() -> int:
    payload = build()
    target = ROOT / "adverge" / "integrity" / "control_plane.json"
    _seal(target, payload)
    print("PASS: sealed %d trust file(s) in %s"
          % (len(payload["files"]), target.relative_to(ROOT)))
    return 0


def write_payload(root: Path) -> int:
    """Seal a staged package tree: its shipped trust files, at its own bytes."""
    target = Path(root) / "adverge" / "integrity" / "control_plane.json"
    payload = build_payload(Path(root))
    _seal(target, payload)
    print("PASS: sealed %d payload trust file(s) in %s (%d declared excluded)"
          % (len(payload["files"]), target, len(payload["excluded"])))
    return 0


def check() -> Dict[str, Any]:
    ht = _policy()
    return ht.verify_control_plane(ROOT)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Write or check the control-plane manifest (PART 407).")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--write", action="store_true",
                       help="seal the current trust files (run after committing)")
    group.add_argument("--check", action="store_true",
                       help="exit non-zero when a trust file differs from the manifest")
    parser.add_argument("--json", action="store_true", help="machine-readable report")
    parser.add_argument("--payload-root", type=Path, default=None,
                        help="write the manifest for a staged package root "
                             "(requires --write) instead of this checkout")
    args = parser.parse_args(argv)

    if args.payload_root is not None:
        if not args.write:
            parser.error("--payload-root requires --write")
        return write_payload(args.payload_root)

    if args.write:
        return write()

    report = check()
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print("%s: %d file(s) checked, anchor %s"
              % ("PASS" if report.get("ok") else "FAIL",
                 int(report.get("checked") or 0), report.get("anchor")))
        print("  %s" % report.get("reason"))
        for row in report.get("changed") or []:
            print("  changed  %s  manifest %s  disk %s"
                  % (row.get("path"), row.get("expected"), row.get("actual")))
        for rel in report.get("missing") or []:
            print("  missing  %s" % rel)
        for rel in report.get("uncovered") or []:
            print("  uncovered  %s" % rel)
    if args.check:
        return 0 if report.get("ok") else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
