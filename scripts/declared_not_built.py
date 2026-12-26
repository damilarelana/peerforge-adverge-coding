#!/usr/bin/env python3
"""The declared-vs-built register (COD-14).

`docs/CAPABILITIES.md` said "0 modules (all declared paths implemented)". That was true of
the paths the scan could see — `adverge/**.py` — and false of the document: Part 239's
checklist declares `packaging/systemd/`, `docs/installation.md` and
`adverge/cli/install.py`, and none of them existed. A register that cannot see a
declaration reports a zero with the authority of a measurement.

Three kinds, because they are different gaps with different owners:

* `capability` — a file under `adverge/`, `packages/`, `packaging/`;
* `doc` — a file under `docs/`;
* `test` — a file under `tests/`.

Each entry carries the Part that declares it and one of four states:

* `forbidden`  — the spec says the path must **not** exist;
* `superseded` — a package or a decision owns the name, and `why` names it;
* `absent`     — declared, not built, not forbidden: a real gap;
* `doc_absent` / `test_absent` — the same, for a document and a test, so a reader can tell
  a missing capability from a missing note about one.

**The gate is the point**: an entry whose path now exists is `stale_declaration` and fails.

    python3 scripts/declared_not_built.py            # rewrite the register
    python3 scripts/declared_not_built.py --check     # fail on a stale entry
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

_HERE = Path(__file__).resolve()
ROOT = _HERE.parents[1]
CHECKOUT = next((parent for parent in _HERE.parents
                 if (parent / "design").is_dir() and (parent / "development").is_dir()),
                ROOT)
REGISTER = ROOT / "docs" / "declared_not_built.json"
SPEC = CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"

sys.path.insert(0, str(ROOT / "scripts"))
import docs_claims  # noqa: E402

#: Why a declared path that is not a file is not a capability gap. Each entry names what
#: owns the name, so an absence is a decision rather than a mystery.
SUPERSEDED = {
    "adverge/ledger.py": "package-wins: adverge/ledger/ (Part 5.y collision rule)",
    "adverge/orchestrator.py": "package-wins: adverge/orchestrator/ (Part 5.y)",
    "adverge/events.py": "package-wins: adverge/events/ — Part 144's `emit_event` now exists "
                         "there (v9.11), with the scope required rather than guessed; the "
                         "module path is what is superseded, not the symbol",
    "adverge/cli/install.py": "the capability is adverge/install.py: a module and a package "
                              "of the same name are one directory entry, and every caller "
                              "imports adverge/cli.py",
}

#: Declared, not built, and the decision that keeps it that way. An `absent` row with a
#: reason is a decision; without one it is an aspiration nobody owns.
DECIDED_ABSENT = {
    "packages/dsh-adverge/package.json": "the Node/Dsh bundle is declared by Part 239 §307.8 "
        "and not built: this tree ships the Python engine and the web UI, and a half-built "
        "Node package would be a second, untested surface. Closing it means building the "
        "bundle and its own test harness, not adding five files.",
    "packages/dsh-adverge/cordis.patch.yml": "same Node/Dsh bundle (Part 239 §307.8)",
    "packages/dsh-adverge/src/index.ts": "same Node/Dsh bundle (Part 239 §307.8)",
    "packages/dsh-adverge/src/tools.ts": "same Node/Dsh bundle (Part 239 §307.8)",
    "packages/dsh-adverge/src/config.ts": "same Node/Dsh bundle (Part 239 §307.8)",
}

PREFIXES = ("adverge", "packages", "packaging", "docs", "tests")

STATES = ("forbidden", "superseded", "absent", "doc_absent", "test_absent")


def forbidden_paths() -> set:
    """The inventory tool's own table, imported rather than copied.

    A forbidden path the spec says must *not* exist is not a gap, and reporting it as
    `absent` would be a new false claim in the register that exists to remove them.
    """
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import build_inventory
        return set(getattr(build_inventory, "FORBIDDEN_PATHS", set()))
    except Exception:
        return set()


def build(root: Path = ROOT, spec: Path | None = None) -> dict:
    declared, lines = docs_claims.scan(Path(root), spec or SPEC, PREFIXES)
    forbidden = forbidden_paths()
    entries = []
    for path in sorted(declared):
        if (root / path).is_file():
            continue
        kind = docs_claims.kind_of(path)
        if path in forbidden:
            state, why = "forbidden", "the specification says this path must not exist"
        elif path in SUPERSEDED:
            state, why = "superseded", SUPERSEDED[path]
        elif path in DECIDED_ABSENT:
            state, why = "absent", DECIDED_ABSENT[path]
        elif kind == "doc":
            state, why = "doc_absent", "declared in Part %s; not written" % declared[path]
        elif kind == "test":
            state, why = "test_absent", "declared in Part %s; the suite does not carry it" % declared[path]
        else:
            parent = (root / path).parent
            state, why = "absent", ("parent exists: %s/" % parent.relative_to(root)
                                    if parent.is_dir() else "no parent directory either")
        entries.append({"path": path, "part": declared[path], "kind": kind,
                        "line": lines.get(path), "state": state, "why": why})
    counts = {}
    for row in entries:
        counts[row["state"]] = counts.get(row["state"], 0) + 1
    by_kind = {}
    for row in entries:
        by_kind[row["kind"]] = by_kind.get(row["kind"], 0) + 1
    return {"spec": "peerforge-adverge-v9.10-spec.md",
            "declared_paths": len(declared),
            "built_as_named": len(declared) - len(entries),
            "not_built": len(entries), "by_state": counts, "by_kind": by_kind,
            "entries": entries,
            "note": ("scanned: adverge/, packages/, packaging/, docs/, tests/ by declared "
                     "file path; a directory or a symbol reference is not a build artefact"),
            "scanned_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())}


def check(register: dict, root: Path = ROOT) -> dict:
    entries = register.get("entries") or []
    stale = [row["path"] for row in entries
             if (root / str(row.get("path") or "")).is_file()]
    unknown = [row["path"] for row in entries
               if str(row.get("state") or "") not in STATES]
    return {"status": "FAIL" if (stale or unknown) else "PASS",
            "stale_declaration": stale, "unknown_state": unknown,
            "entries": len(entries),
            "absent": [row["path"] for row in entries
                       if str(row.get("state")) in ("absent", "doc_absent", "test_absent")]}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--limit", type=int, default=0,
                        help="print at most N entries (the register always carries all)")
    args = parser.parse_args(argv)
    if args.check:
        if not REGISTER.is_file():
            print("no register at %s" % REGISTER, file=sys.stderr)
            return 2
        state = check(json.loads(REGISTER.read_text(encoding="utf-8")))
        if args.json:
            print(json.dumps(state, indent=2, sort_keys=True))
        else:
            print("declared-not-built: %s (%d entries, %d absent)"
                  % (state["status"], state["entries"], len(state["absent"])))
            for path in state["stale_declaration"][:20]:
                print("  STALE %s exists now — remove its register entry" % path)
            for path in state["unknown_state"][:20]:
                print("  UNKNOWN %s has no declared state" % path)
        return 1 if state["status"] == "FAIL" else 0
    block = build()
    REGISTER.parent.mkdir(parents=True, exist_ok=True)
    REGISTER.write_text(json.dumps(block, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8")
    if args.json:
        print(json.dumps({key: block[key] for key in
                          ("declared_paths", "built_as_named", "not_built",
                           "by_state", "by_kind")}, indent=2, sort_keys=True))
    else:
        print("declared: %d · built as named: %d · not built: %d"
              % (block["declared_paths"], block["built_as_named"], block["not_built"]))
        print("  by state: %s" % block["by_state"])
        print("  by kind:  %s" % block["by_kind"])
        shown = block["entries"][:args.limit] if args.limit else block["entries"]
        for row in shown:
            print("  %-11s %-52s part %-5s %s"
                  % (row["state"], row["path"], row["part"], row["why"][:60]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
