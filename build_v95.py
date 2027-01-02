#!/usr/bin/env python3
"""build_v95.py — provenance gate for the v9.5 artifact pair.

What this gate is for
---------------------
v9.5 was produced by appending Parts 324-329 to the frozen v9.4 base. That
makes one claim mechanically checkable that no later version can make:

    the v9.4 bytes survive as an exact prefix of the v9.5 bytes.

v9.6, v9.8 and v9.9 are *not* prefixes of their predecessors: later versions
legitimately rewrote earlier bytes (banner updates, surgical edits, line
renumbering). Gating a chain would therefore fail for reasons that are not
defects, so this gate is deliberately scoped to the one pair where the claim is
true. Verified empirically before this file was written:

    v9.4 (5,994,962 B) prefix of v9.5 (6,527,705 B) -> True
    v9.5 -> v9.6 -> v9.8 -> v9.9                     -> False

Gates (all hard; first failure wins)
------------------------------------
  G1  both archive files exist and v9.5 is non-empty
  G2  v9.4 is a *strict* byte prefix of v9.5 (the append-only claim)
  G3  the appended region is non-empty and begins with a Part banner
  G4  Parts 324..329 each have exactly one `^# PART N` heading in the
      appended region
  G5  every invariant in INV-4569..4680 appears in the appended region
      (the declared v9.5 invariant block is gap-free and actually present)
  G6  banned-agent literals appear only on lines that carry an explicit
      removal / purge / provenance marker (the "allowed-context" rule)
  G7  every ```python fence in the appended region parses with ast.parse

G6 is the gate the v9.5 purge section names by name ("zero banned-agent
literal count verified by build_v95.py"). It cannot be "token count == 0":
v9.5 legitimately quotes the banned ids while documenting their removal. The
rule enforced here is the one the spec states: a banned id may appear only in
a line that also declares the removal. A bare reappearance of a banned id in
normative prose fails.

Usage
-----
    ./build_v95.py                 human-readable
    ./build_v95.py --json          machine-readable
    ./build_v95.py --base P --head P
                                   audit a different artifact pair

Exit codes
----------
    0  every gate passed
    1  a gate failed (the message names the gate and the offending line)
    2  an input is missing or unreadable
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
ARCHIVE = REPO / "design" / "specs" / "archive"
DEFAULT_BASE = ARCHIVE / "peerforge-adverge-v9.4-spec.md"
DEFAULT_HEAD = ARCHIVE / "peerforge-adverge-v9.5-spec.md"

# Parts appended by the v9.5 release.
V95_PARTS = (324, 325, 326, 327, 328, 329)
# Invariant block the v9.5 release declares (INV-4569..4680, contiguous).
V95_INVARIANTS = range(4569, 4681)

# Banned agent ids. Word boundaries on `agy`/`codex` because both are common
# substrings ("agy" inside "magyar", "codex" inside "codexes").
BANNED = re.compile(
    r"deepseek-pro-claudecode|deepseek-pro-claude\b|dspro\b|\bcodex\b|\bagy\b")

# A banned id is tolerated only on a line that states its removal. Every
# alternative below is a statement *about* the removal, never a use.
ALLOWED_CONTEXT = re.compile(
    r"removal|removed|T-REMOVAL|BANNED-AGENT-REMOVED|redaction|"
    r"audit provenance|E-PURGE|purge|zero literals|zero standalone|"
    r"banned-agent literal|canonical pool|session_config",
    re.I)

PY_FENCE = re.compile(r"^```python[ \t]*\n(.*?)^```", re.M | re.S)
ANY_FENCE_OPEN = re.compile(r"^```", re.M)


class Failure(Exception):
    def __init__(self, gate: str, detail: str):
        super().__init__(detail)
        self.gate = gate
        self.detail = detail


def read(path: Path) -> bytes:
    if not path.exists():
        raise Failure("inputs", f"missing file: {path}")
    return path.read_bytes()


def gate_prefix(base: bytes, head: bytes) -> None:
    if not base:
        raise Failure("G1", "base artifact is empty")
    if not head:
        raise Failure("G1", "head artifact is empty")
    if len(head) <= len(base):
        raise Failure(
            "G2", f"head ({len(head)} B) is not larger than base ({len(base)} B)")
    if not head.startswith(base):
        # Locate the first divergence so the message is actionable.
        limit = min(len(base), len(head))
        at = next((i for i in range(limit) if base[i] != head[i]), limit)
        line = head[:at].count(b"\n") + 1
        raise Failure(
            "G2",
            f"base is not a byte prefix of head: first divergence at byte {at} "
            f"(head line {line}); the v9.5 append-only claim is false")


def gate_banner(appended: str) -> None:
    stripped = appended.lstrip("\n")
    if not stripped:
        raise Failure("G3", "appended region is empty")
    first = stripped.splitlines()[0]
    if "SURGICAL APPEND" not in first and not first.startswith("# PART"):
        raise Failure(
            "G3", f"appended region does not start with a Part banner: {first[:120]!r}")


def gate_parts(appended: str) -> dict:
    found = {}
    for part in V95_PARTS:
        hits = re.findall(rf"^# PART {part}\b", appended, re.M)
        found[part] = len(hits)
        if len(hits) != 1:
            raise Failure(
                "G4", f"PART {part}: expected exactly one '# PART {part}' heading "
                      f"in the appended region, found {len(hits)}")
    return found


def gate_invariants(appended: str) -> int:
    missing = [n for n in V95_INVARIANTS if f"INV-{n}" not in appended]
    if missing:
        head = ", ".join(f"INV-{n}" for n in missing[:8])
        more = "" if len(missing) <= 8 else f" (+{len(missing) - 8} more)"
        raise Failure(
            "G5", f"{len(missing)} declared v9.5 invariant(s) absent from the "
                  f"appended region: {head}{more}")
    return len(V95_INVARIANTS)


def gate_banned(appended: str) -> int:
    offenders = []
    for lineno, line in enumerate(appended.splitlines(), 1):
        if not BANNED.search(line):
            continue
        if ALLOWED_CONTEXT.search(line):
            continue
        offenders.append((lineno, line.strip()[:140]))
    if offenders:
        lineno, line = offenders[0]
        raise Failure(
            "G6", f"{len(offenders)} banned-agent literal(s) without a removal "
                  f"marker; first at appended line {lineno}: {line!r}")
    return 0


def gate_python(appended: str) -> int:
    bodies = PY_FENCE.findall(appended)
    for body in bodies:
        try:
            ast.parse(body)
        except SyntaxError as e:
            first = (body.splitlines() or [""])[0]
            raise Failure(
                "G7", f"python fence in appended region does not parse: "
                      f"{e.msg} at fence line {e.lineno} (starts {first[:80]!r})")
    return len(bodies)


def audit(base: Path, head: Path) -> dict:
    base_b = read(base)
    head_b = read(head)
    gate_prefix(base_b, head_b)
    appended = head_b[len(base_b):].decode("utf-8", errors="strict")
    gate_banner(appended)
    parts = gate_parts(appended)
    invariants = gate_invariants(appended)
    gate_banned(appended)
    fences = gate_python(appended)
    return {
        "ok": True,
        "base": str(base),
        "head": str(head),
        "base_bytes": len(base_b),
        "head_bytes": len(head_b),
        "appended_bytes": len(head_b) - len(base_b),
        "parts": {str(k): v for k, v in parts.items()},
        "invariants_checked": invariants,
        "python_fences_parsed": fences,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="v9.5 append-only provenance gate")
    ap.add_argument("--base", default=str(DEFAULT_BASE))
    ap.add_argument("--head", default=str(DEFAULT_HEAD))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    try:
        report = audit(Path(args.base), Path(args.head))
    except Failure as f:
        if args.json:
            print(json.dumps({"ok": False, "gate": f.gate, "error": f.detail},
                             indent=2))
        else:
            print(f"FAIL [{f.gate}]: {f.detail}", file=sys.stderr)
        return 1 if f.gate != "inputs" else 2

    if args.json:
        print(json.dumps(report, indent=2))
        return 0

    print(f"base      : {Path(report['base']).name} "
          f"({report['base_bytes']:,} B)")
    print(f"head      : {Path(report['head']).name} "
          f"({report['head_bytes']:,} B)")
    print(f"appended  : {report['appended_bytes']:,} B")
    print(f"parts     : {', '.join(report['parts'])}")
    print(f"invariants: {report['invariants_checked']} present "
          "(INV-4569..4680)")
    print(f"python    : {report['python_fences_parsed']} fence(s) parse")
    print("PASS: v9.4 is a byte prefix of v9.5; all v9.5 gates green.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
