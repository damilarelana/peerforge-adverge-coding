#!/usr/bin/env python3
"""gate_selftest.py — prove the §309 CI gates actually bite.

A gate that has never been seen to fail is decoration. Each case copies the real
spec to a temp file, applies ONE mutation, and asserts the named gate exits 1 (or
2 = cannot determine), with the mutation removed afterwards.

Cases:
  1  duplicate a `# PART` heading            -> check_parts fails (P1)
  2  reference a Part number nobody declares -> check_parts fails (P2)
  3  open a fence and never close it         -> check_fences fails (a)
  4  put a `# PART` heading in a prose fence -> check_fences fails (b)
  5  duplicate an INV definition row         -> check_inv fails (I1)
  6  prose that merely MENTIONS the marker   -> check_parts still sees the reference
     (a line describing `--- BEGIN VERBATIM ... END VERBATIM ---` must not open a
     quoted region; this case exists because a sentence in 309.2.3 once did exactly
     that and silently hid 20 reference checks)

Run: python3 scripts/continuity/gate_selftest.py
Exit 0 only when the clean spec passes every gate and every mutation is rejected.
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

_HERE = Path(__file__).resolve()
ROOT = _HERE.parents[2]  # application root (development/code)
CHECKOUT = next((parent for parent in _HERE.parents
                 if (parent / "design").is_dir() and (parent / "development").is_dir()),
                ROOT)
SPEC = CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"
GATES = {
    "parts": ROOT / "scripts" / "continuity" / "check_parts.py",
    "inv": ROOT / "scripts" / "continuity" / "check_inv.py",
    "fences": ROOT / "scripts" / "continuity" / "check_fences.py",
    "defaults": ROOT / "scripts" / "continuity" / "check_defaults.py",
}


def run(gate: str, spec: Path):
    p = subprocess.run([sys.executable, str(GATES[gate]), str(spec)],
                       capture_output=True, text=True)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def mutate(name: str, fn) -> bool:
    tmp = Path(tempfile.mkdtemp(prefix="pf-gate-"))
    try:
        target = tmp / SPEC.name
        shutil.copy2(SPEC, target)
        text = target.read_text(encoding="utf-8")
        mutated = fn(text)
        if mutated == text:
            print(f"FAIL {name}: mutation changed nothing")
            return False
        target.write_text(mutated, encoding="utf-8")
        gate = fn.__dict__["gate"]
        code, out = run(gate, target)
        ok = code != 0
        print(("PASS" if ok else "FAIL"), name, "->", gate, f"(exit {code})")
        if not ok:
            print(out[-800:])
        return ok
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def dup_part(text: str) -> str:
    m = re.search(r"(?m)^# PART 348:.*\n", text)
    assert m is not None, "PART 348 heading not found; self-test cannot run"
    return text[:m.end()] + m.group(0) + text[m.end():]


def ref_undeclared(text: str) -> str:
    return text.replace("\n# PART 2: THE FOUR MODES", "\nSee Part 999 for details.\n\n# PART 2: THE FOUR MODES", 1)


def unclosed_fence(text: str) -> str:
    return text + "\n\n```python\nprint('never closed')\n"


def heading_in_prose_fence(text: str) -> str:
    return text + "\n\n```markdown\n# PART 999: inside a prose fence\n```\n"


def new_off_switch(text: str) -> str:
    """A new `enabled: false` with no register row must be rejected."""
    block = '\n```json\n{ "unregistered_feature": { "enabled": false } }\n```\n'
    return text.replace("\n# PART 2: THE FOUR MODES", block + "\n# PART 2: THE FOUR MODES", 1)


def inline_marker_mention(text: str) -> str:
    """Prose mentioning the marker must not open a quoted region."""
    marker_line = "\nThe exclusion rule reads `--- BEGIN VERBATIM ... END VERBATIM ---`, see Part 999.\n"
    return text.replace("\n# PART 2: THE FOUR MODES", marker_line + "\n# PART 2: THE FOUR MODES", 1)


def dup_inv(text: str) -> str:
    m = re.search(r"(?m)^\| INV-\d+ \|[^\n]*\n", text)
    assert m is not None, "no invariant definition row found; self-test cannot run"
    return text[:m.end()] + m.group(0) + text[m.end():]


def main() -> int:
    print("baseline (clean spec must pass every gate):")
    ok = True
    for gate in GATES:
        code, out = run(gate, SPEC)
        clean = code == 0
        ok &= clean
        print(("PASS" if clean else "FAIL"), f"baseline {gate}", f"(exit {code})")
        if not clean:
            print(out[-600:])

    print("\nmutations (each must be rejected):")
    for fn, gate in ((dup_part, "parts"), (ref_undeclared, "parts"),
                     (unclosed_fence, "fences"), (heading_in_prose_fence, "fences"),
                     (dup_inv, "inv"), (inline_marker_mention, "parts"),
                     (new_off_switch, "defaults")):
        fn.__dict__["gate"] = gate
        ok &= mutate(fn.__name__, fn)

    total = 7 + len(GATES)
    print(f"\nRESULT: {'PASS' if ok else 'FAIL'} ({'all' if ok else 'not all'} gate self-test cases)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
