#!/usr/bin/env python3
"""Mutation tests for the continuity gates (Part 342 §342.5).

Each case copies the minimum tree the validator reads, applies one mutation,
runs the real `scripts/continuity/validate_spec.py`, and asserts that the
expected named check fails. A baseline copy must pass all 18 checks first, so a
test cannot "pass" because the validator is broken for every input.

Run: python3 mutation_test.py
Exit 0 only when the baseline passes and every mutation is rejected.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VALIDATOR = ROOT / "scripts" / "continuity" / "validate_spec.py"
SPEC = ROOT / "design" / "specs" / "peerforge-adverge-v9.9-spec.md"
FOUND = ROOT / "FOUNDATIONS"
MCP_JSON = ROOT / ".mcp.json"


def copy_tree(dst: Path) -> None:
    (dst / "design" / "specs").mkdir(parents=True)
    (dst / "scripts" / "continuity").mkdir(parents=True)
    shutil.copytree(FOUND, dst / "FOUNDATIONS")
    shutil.copy2(SPEC, dst / "design" / "specs" / SPEC.name)
    shutil.copy2(VALIDATOR, dst / "scripts" / "continuity" / "validate_spec.py")
    if MCP_JSON.is_file():
        shutil.copy2(MCP_JSON, dst / ".mcp.json")


def run(dst: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(dst / "scripts" / "continuity" / "validate_spec.py")],
        cwd=str(dst), capture_output=True, text=True, check=False,
    )


def case(name: str, mutate, expected: str) -> bool:
    tmp = Path(tempfile.mkdtemp(prefix="pf-mutation-"))
    try:
        copy_tree(tmp)
        mutate(tmp)
        proc = run(tmp)
        text = (proc.stdout or "") + (proc.stderr or "")
        ok = proc.returncode != 0 and expected in text
        print(("PASS" if ok else "FAIL"), name, "->", expected,
              "(exit %d)" % proc.returncode)
        if not ok:
            print(text[-1200:])
        return ok
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def baseline() -> bool:
    tmp = Path(tempfile.mkdtemp(prefix="pf-baseline-"))
    try:
        copy_tree(tmp)
        proc = run(tmp)
        ok = proc.returncode == 0 and "All 18 checks passed" in (proc.stdout or "")
        print(("PASS" if ok else "FAIL"), "baseline -> all 18 checks")
        if not ok:
            print(((proc.stdout or "") + (proc.stderr or ""))[-2000:])
        return ok
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def mutate_spec_append(tmp: Path) -> None:
    path = tmp / "design" / "specs" / SPEC.name
    path.write_text(path.read_text(encoding="utf-8") + "\n# mutation: base drift\n", encoding="utf-8")


def mutate_stub_marker(tmp: Path) -> None:
    import yaml
    data = yaml.safe_load((tmp / "FOUNDATIONS" / "stubs.yaml").read_text(encoding="utf-8"))
    marker = data["stubs"][0]["spec_marker"]
    path = tmp / "design" / "specs" / SPEC.name
    path.write_text(path.read_text(encoding="utf-8").replace(marker, "MUTATED-STUB-MARKER", 1), encoding="utf-8")


def mutate_removal_ledger(tmp: Path) -> None:
    (tmp / "FOUNDATIONS" / "removal_ledger.jsonl").unlink()


def mutate_foundations_hash(tmp: Path) -> None:
    path = tmp / "FOUNDATIONS" / "palette.yaml"
    path.write_text(path.read_text(encoding="utf-8") + "\nmutation: true\n", encoding="utf-8")


def mutate_duplicate_invariant(tmp: Path) -> None:
    """Duplicate one definition row: check 17 must reject it."""
    import re as _re
    path = tmp / "design" / "specs" / SPEC.name
    text = path.read_text(encoding="utf-8")
    match = _re.search(r"(?m)^\| (INV-\d+) \|[^\n]*\n", text)
    if not match:
        raise RuntimeError("no invariant row found to duplicate")
    row = match.group(0)
    path.write_text(text[:match.end()] + row + text[match.end():], encoding="utf-8")


def mutate_mcp_forbidden_import(tmp: Path) -> None:
    path = tmp / "FOUNDATIONS" / "mcp_server.py"
    path.write_text(path.read_text(encoding="utf-8") + "\nimport socket\n", encoding="utf-8")


def main() -> int:
    checks = []
    checks.append(baseline())
    checks.append(case("spec_append", mutate_spec_append, "drift"))
    checks.append(case("missing_stub_marker", mutate_stub_marker, "stub_and_freeze"))
    checks.append(case("missing_removal_ledger", mutate_removal_ledger, "removal_adr"))
    checks.append(case("foundations_hash", mutate_foundations_hash, "hash_match"))
    checks.append(case("mcp_forbidden_import", mutate_mcp_forbidden_import, "mcp_hygiene"))
    checks.append(case("duplicate_invariant", mutate_duplicate_invariant, "invariant_unique"))
    print("\n%d/%d mutation checks passed" % (sum(checks), len(checks)))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
