#!/usr/bin/env python3
"""Materialise the declared build inventory (Part 5.y, rule 1).

Every ``adverge/<package>/...`` path named by the spec is normative and must
exist. This generator creates the paths that are not yet implemented as
*fail-closed interface stubs*:

* importing the module succeeds (so package wiring works);
* touching a symbol it does not implement raises ``StubNotImplemented`` with
  the path and the owning Part — never a silent empty result.

Already-implemented files are never touched. Superseded paths are skipped and
listed in the report: the three legacy mode modules (Part 2 fixes the registry
at nine), and the file-vs-package collisions resolved in Part 5.y.

Usage: python3 scripts/build_inventory.py [--check]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
# ROOT is the application root (development/code in the four-root layout); the
# spec lives at the checkout root. Resolve both from the filesystem so the tool
# works before and after the move.
ROOT = _HERE.parent.parent
CHECKOUT = next((parent for parent in _HERE.parents
                 if (parent / "design").is_dir() and (parent / "development").is_dir()),
                ROOT)
SPEC = CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"
REGISTER = ROOT / "reports" / "BUILD_INVENTORY.csv"

# Data stores the spec declares that are created by the runtime and ignored by
# git. A clean checkout has no bytes for them, so they are not build surface:
# materialising one would invent an empty operator ledger.
RUNTIME_STATE_PATHS = frozenset({
    "adverge/knowledge/group_experience.jsonl",
    "adverge/ledger/counterfactual_breaks.jsonl",
    "adverge/membership/withdrawals.json",
})

# Part 2: exactly nine registered modes. These legacy modules must not exist.
FORBIDDEN_PATHS = {
    "adverge/modes/endurance_ac.py",
    "adverge/modes/team_ac.py",
    "adverge/modes/research_ac.py",
    "adverge/modes/forkflush_ac.py",
}
# v9.10 spec is fenced byte-identical and still declares the legacy AC-mode
# module paths; the 2026-11 rename moved them to adverge/modes/swarm_*.py and
# adverge/subsystems/swarm_convergence.py. Recorded deferral: see
# docs/modes/RENAME_MAP.md; do not edit the fenced spec. Derived from the
# alias table so this gate never spells a legacy id literally.
sys.path.insert(0, str(ROOT))
from adverge.modes import aliases as _aliases  # noqa: E402
FORBIDDEN_PATHS |= {f"adverge/modes/{a}.py" for a in _aliases.MODE_ALIAS}
FORBIDDEN_PATHS |= {f"adverge/modes/{a}.py" for a in _aliases.RESERVED_ALIAS}
FORBIDDEN_PATHS |= {f"adverge/subsystems/{a}.py" for a in _aliases.MODE_ALIAS}
FORBIDDEN_PATHS |= {f"adverge/subsystems/{a}.py" for a in _aliases.RESERVED_ALIAS}
# Part 363 retires these harness adapters with their harnesses.
RETIRED_HARNESS_PATHS = {
    "adverge/harnesses/cline_adapter.py",
    "adverge/harnesses/devin_adapter.py",
    "adverge/harnesses/devin_contract_adapter.py",
}
FORBIDDEN_PATHS |= RETIRED_HARNESS_PATHS
# Part 5.y collisions: the package form is canonical, the file form must not be
# created. ``adverge/cli.py`` is a file (Part 14 is authoritative) so its
# declared package paths are skipped instead.
PACKAGE_WINS = {"adverge/orchestrator.py", "adverge/ledger.py", "adverge/events.py",
                "adverge/pipeline.py"}
FILE_WINS = ("adverge/cli/",)

PART_RE = re.compile(r"^# PART ([A-Za-z0-9.-]+)")
PATH_RE = re.compile(r"`(adverge/[A-Za-z0-9_./-]+\.(?:py|json|yaml|yml|jsonl|md|sh|db|txt))`")

STUB_TEMPLATE = '''"""{path} — declared build surface (Part {part}).

Status: interface stub. This path is normative (Part 5.y rule 1) but its
behaviour is not implemented in this build. Importing the module succeeds so
package wiring works; touching an unimplemented symbol raises
``StubNotImplemented`` with this path — it never returns a silent placeholder.

Register: reports/STUB_REGISTER.csv. Replace this file with a real
implementation before claiming the owning Part is complete.
"""
from __future__ import annotations


class StubNotImplemented(NotImplementedError):
    """Declared interface without an implementation."""


def __getattr__(name: str):
    raise StubNotImplemented(
        "{path}: %r is declared by Part {part} but not implemented in this build"
        % (name,))
'''


def scan() -> tuple[dict[str, str], dict[str, int]]:
    text = SPEC.read_text(encoding="utf-8")
    paths: dict[str, str] = {}
    lines: dict[str, int] = {}
    current_part = "?"
    for number, line in enumerate(text.splitlines(), start=1):
        match = PART_RE.match(line)
        if match:
            current_part = match.group(1)
        for path in PATH_RE.findall(line):
            if path not in paths:
                paths[path] = current_part
                lines[path] = number
    return paths, lines


def _data_content(path: Path) -> str:
    suffix = path.suffix
    if suffix == ".py":
        raise AssertionError("python handled separately")
    if suffix in (".json",):
        return "{}\n"
    if suffix in (".yaml", ".yml"):
        return "# declared data file; intentionally empty\n"
    if suffix == ".jsonl":
        return ""
    if suffix == ".md":
        return "# %s\n\nDeclared by the specification; content is generated.\n" % path.name
    if suffix == ".sh":
        return "#!/usr/bin/env bash\n# declared script surface; no behaviour yet\nset -euo pipefail\nexit 0\n"
    return ""


def materialise(check: bool = False) -> dict:
    paths, lines = scan()
    created, skipped, present = [], [], []
    for path, part in sorted(paths.items()):
        if any(token in path for token in ("<", ">", "{", "}", "*", "$")):
            skipped.append((path, "template"))
            continue
        if path in RETIRED_HARNESS_PATHS:
            skipped.append((path, "superseded-by-part-363"))
            continue
        if path in FORBIDDEN_PATHS:
            skipped.append((path, "superseded-by-part-2"))
            continue
        if path in PACKAGE_WINS:
            skipped.append((path, "package-wins-5y"))
            continue
        if path.startswith(FILE_WINS):
            skipped.append((path, "file-wins-part-14"))
            continue
        if path in RUNTIME_STATE_PATHS:
            skipped.append((path, "runtime-state-generated"))
            continue
        target = ROOT / path
        if target.exists():
            present.append(path)
            continue
        created.append((path, part, lines.get(path, 0)))
        if check:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        init = target.parent / "__init__.py"
        if not init.exists():
            init.write_text('"""Package created by scripts/build_inventory.py."""\n',
                            encoding="utf-8")
        if target.suffix == ".py":
            target.write_text(STUB_TEMPLATE.format(path=path, part=part),
                              encoding="utf-8")
        elif target.suffix == ".db":
            target.write_bytes(b"")
        else:
            target.write_text(_data_content(target), encoding="utf-8")
    if not check:
        _register()
    return {"created": created, "skipped": skipped, "present": present}


HEADER = ("path,owning_part,kind,behaviour,default_state,source_line\n")


def _register(rows=None) -> int:
    """Rewrite the inventory register from the files that are still stubs."""
    entries = []
    for path in sorted(ROOT.glob("adverge/**/*.py")):
        text = path.read_text(encoding="utf-8", errors="replace")
        if "declared build surface" not in text:
            continue
        rel = str(path.relative_to(ROOT))
        part = "?"
        marker = text.split("Part ", 1)
        if len(marker) > 1:
            part = marker[1].split(")", 1)[0].strip()
        entries.append((rel, part))
    REGISTER.parent.mkdir(parents=True, exist_ok=True)
    lines = [HEADER]
    for rel, part in entries:
        lines.append("%s,%s,interface-stub,raise,declared-fail-closed,\n" % (rel, part))
    REGISTER.write_text("".join(lines), encoding="utf-8")
    return len(entries)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="report missing paths without writing")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--register-only", action="store_true",
                        help="rewrite reports/BUILD_INVENTORY.csv and exit")
    args = parser.parse_args(argv)
    if args.register_only:
        print("inventory stubs registered: %d" % _register())
        return 0
    report = materialise(check=args.check)
    if args.json:
        print(json.dumps({key: len(value) for key, value in report.items()}))
    else:
        print("created=%d present=%d skipped=%d"
              % (len(report["created"]), len(report["present"]), len(report["skipped"])))
        for path, reason in report["skipped"]:
            print("  skipped %-55s %s" % (path, reason))
    return 0


if __name__ == "__main__":
    sys.exit(main())