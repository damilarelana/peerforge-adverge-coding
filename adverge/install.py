"""The single install entry point (Part 239 §307.8, as the tree can actually have it).

The specification names `adverge/cli/install.py`. That path cannot exist beside
`adverge/cli.py`: a module and a package of the same name are the same directory entry, and
the tree keeps `cli.py` because every caller imports it. The **capability** the checklist
wants — one command that takes a fresh checkout to a runnable state and says what it did —
is here, and the spec's path is recorded as superseded in `docs/declared_not_built.json`
with this reason.

What it does, and what it deliberately refuses to do:

* it checks the interpreter version and refuses with a named reason rather than failing
  later inside a dependency;
* it creates the config skeleton and the data directories **only when absent**, and says
  which ones it created (an installer that silently overwrites a config is a data-loss bug);
* it writes a `peerforge` launcher beside the config when asked, and never edits `PATH`:
  changing a user's shell environment from an installer is not reversible by uninstalling;
* it has `--dry-run`, because the first thing anyone does with an installer is want to see
  what it will touch;
* it is idempotent: running it twice changes nothing the second time and reports `unchanged`.

It prints a JSON document so a packaging script can consume the same facts a person reads.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import sys
import sysconfig
from pathlib import Path
from typing import Any, Dict, List, Optional

#: What this build needs. Below this, an install is not attempted — a named refusal beats a
#: traceback three steps later.
MIN_PYTHON = (3, 10)

CONFIG_NAME = "config.json"
DATA_DIRS = ("tasks", "ledger", "logs")
LAUNCHER_NAME = "peerforge"

_LAUNCHER = """#!/bin/sh
# Written by `peerforge install`. It runs the tree it sits beside and adds nothing to PATH.
exec "{python}" -m adverge.cli "$@"
"""


def interpreter_ok(version: Optional[tuple] = None) -> Dict[str, Any]:
    version = version or sys.version_info[:2]
    ok = tuple(version) >= MIN_PYTHON
    return {"ok": ok, "python": "%d.%d" % tuple(version),
            "required": "%d.%d" % MIN_PYTHON,
            "reason": "" if ok else "python_too_old"}


def plan(root: Path, want_launcher: bool = True) -> Dict[str, Any]:
    """What the install would touch. Pure: it reads the tree and creates nothing."""
    root = Path(root)
    creates = []
    if not (root / CONFIG_NAME).is_file():
        creates.append(str(root / CONFIG_NAME))
    for name in DATA_DIRS:
        if not (root / name).is_dir():
            creates.append(str(root / name) + "/")
    launcher = root / "bin" / LAUNCHER_NAME
    if want_launcher and not launcher.is_file():
        creates.append(str(launcher))
    return {"root": str(root), "creates": creates, "unchanged": not creates,
            "python": interpreter_ok()}


def apply(root: Path, plan_block: Dict[str, Any], dry_run: bool = False) -> Dict[str, Any]:
    """Perform the plan. Never overwrites, never edits `PATH`."""
    root = Path(root)
    if not plan_block["python"]["ok"]:
        return {"status": "refused", "reason": plan_block["python"]["reason"]}
    if dry_run:
        return {"status": "dry_run", "would_create": plan_block["creates"]}
    created: List[str] = []
    for target in plan_block["creates"]:
        path = Path(target)
        if target.endswith("/"):
            path.mkdir(parents=True, exist_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.name == CONFIG_NAME:
                path.write_text("{}\n", encoding="utf-8")
            else:
                path.write_text(_LAUNCHER.format(python=sys.executable), encoding="utf-8")
                path.chmod(0o755)
        created.append(target)
    return {"status": "installed" if created else "unchanged", "created": created,
            "next": "run `%s run \"<task>\"`" % (
                str(root / "bin" / LAUNCHER_NAME) if (root / "bin" / LAUNCHER_NAME).is_file()
                else "python3 -m adverge.cli run")}


def report(root: Path, block: Dict[str, Any]) -> str:
    lines = ["root: %s" % root,
             "python: %s (needs >= %d.%d)" % (block["python"]["python"],
                                              *MIN_PYTHON),
             "status: %s" % block.get("status", "planned")]
    for item in block.get("created") or block.get("creates") or []:
        lines.append("  + %s" % item)
    if block.get("reason"):
        lines.append("  refused: %s" % block["reason"])
    if block.get("next"):
        lines.append("next: %s" % block["next"])
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="peerforge install", description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-launcher", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    block = plan(Path(args.root), want_launcher=not args.no_launcher)
    result = apply(Path(args.root), block, dry_run=args.dry_run)
    merged = dict(block, **result)
    if args.json:
        print(json.dumps(merged, indent=2, sort_keys=True))
    else:
        print(report(Path(args.root), merged))
    return 0 if result["status"] in ("installed", "unchanged", "dry_run") else 2


if __name__ == "__main__":
    raise SystemExit(main())
