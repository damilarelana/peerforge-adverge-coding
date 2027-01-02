"""Build doctor (Parts 14, 26, 88, 233).

Exit codes are uniform: 0 pass, 1 fail, 2 cannot determine.

``--modes`` asserts the on-disk mode-module list equals ``registry.PORTED_MODES``
exactly.
``counterexample_ac`` is a non-registered verification-phase runner (Part 2) and
is excluded by name, not by pattern.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
MODE_DIR = REPO_ROOT / "adverge" / "modes"
# Helpers that live beside the modes but are not modes: `pool` is the per-mode
# agent-pool resolver and `aliases` the rename read-compat shim; counting either as
# a mode made --modes report "extra=[...]".
NON_MODE_MODULES = {"__init__", "_common", "_roles", "ac_integrity",
                    "exhaustion_guard", "convergence", "counterexample_ac", "pool",
                    "aliases", "registry"}
REQUIRED_TOOLS = ("pytest", "coverage", "mypy", "ruff", "radon")


def check_modes() -> Tuple[bool, List[str], List[str]]:
    from adverge.modes.registry import PORTED_MODES

    on_disk = sorted(path.stem for path in MODE_DIR.glob("*.py")
                     if path.stem not in NON_MODE_MODULES)
    expected = sorted(PORTED_MODES)
    messages = []
    ok = True
    if on_disk != expected:
        missing = sorted(set(expected) - set(on_disk))
        extra = sorted(set(on_disk) - set(expected))
        messages.append("mode modules differ from MODES: missing=%s extra=%s"
                        % (missing, extra))
        ok = False
    else:
        messages.append("mode modules match MODES (%d)" % len(expected))
    for module in expected:
        try:
            __import__("adverge.modes.%s" % module)
        except Exception as exc:
            messages.append("import adverge.modes.%s failed: %s" % (module, exc))
            ok = False
    return ok, messages, expected


def check_config() -> Tuple[bool, List[str]]:
    from adverge.config_loader import load_global_config, validate_config
    from adverge.orchestrator import validate_pool

    messages = []
    try:
        config = load_global_config()
        validate_config(config)
        validate_pool(config)
    except Exception as exc:
        return False, ["config rejected: %s" % exc]
    messages.append("config readable and schema-valid")
    modes = config.get("modes", {})
    from adverge.modes.registry import PORTED_MODES
    missing = sorted(set(PORTED_MODES) - set(modes))
    if missing:
        messages.append("config is missing mode blocks: %s" % missing)
        return False, messages
    messages.append("all %d modes configured" % len(PORTED_MODES))
    return True, messages


def check_tools() -> Tuple[bool, List[str]]:
    messages = []
    ok = True
    for tool in REQUIRED_TOOLS:
        path = shutil.which(tool)
        if path:
            messages.append("%s: %s" % (tool, path))
        else:
            messages.append("%s: MISSING" % tool)
            ok = False
    return ok, messages


def check_invariants() -> Tuple[bool, List[str]]:
    from adverge.invariants.engine import InvariantEngine, core_invariants

    report = InvariantEngine(core_invariants(REPO_ROOT / "ledger")).run()
    messages = ["%s: %s" % (row["id"], row["detail"])
                for row in report["results"]]
    for row in report["failed"]:
        messages.append("FAILED %s: %s" % (row["id"], row["detail"]))
    return bool(report["ok"]), messages


def check_imports() -> Tuple[bool, List[str]]:
    modules = ["adverge.orchestrator", "adverge.modes.swarm_convergence",
               "adverge.knowledge.group_experience", "adverge.phases.verify",
               "gui.backend.main"]
    messages = []
    ok = True
    for module in modules:
        try:
            __import__(module)
            messages.append("%s: import ok" % module)
        except Exception as exc:
            messages.append("%s: %s" % (module, exc))
            ok = False
    return ok, messages


def main(argv: List[str] | None = None) -> int:
    # Keys live outside the checkout; load them once before any check runs.
    from adverge.security import secrets_store
    secrets_store.load_env_file()
    argv = list(argv if argv is not None else sys.argv[1:])
    if not argv:
        argv = ["--all"]
    ran = False
    failures = 0
    cannot = 0

    if "--modes" in argv or "--all" in argv:
        ran = True
        ok, messages, expected = check_modes()
        print("modes: %s" % ("PASS" if ok else "FAIL"))
        for message in messages:
            print("  " + message)
        failures += 0 if ok else 1

    if "--check-config" in argv or "--all" in argv:
        ran = True
        ok, messages = check_config()
        print("config: %s" % ("PASS" if ok else "FAIL"))
        for message in messages:
            print("  " + message)
        failures += 0 if ok else 1

    if "--tools" in argv or "--all" in argv:
        ran = True
        ok, messages = check_tools()
        print("tools: %s" % ("PASS" if ok else "FAIL"))
        for message in messages:
            print("  " + message)
        failures += 0 if ok else 1

    if "--invariants" in argv or "--all" in argv:
        ran = True
        ok, messages = check_invariants()
        print("invariants: %s" % ("PASS" if ok else "FAIL"))
        for message in messages:
            print("  " + message)
        failures += 0 if ok else 1

    if "--all" in argv:
        ran = True
        ok, messages = check_imports()
        print("imports: %s" % ("PASS" if ok else "FAIL"))
        for message in messages:
            print("  " + message)
        failures += 0 if ok else 1

    if not ran:
        print("usage: adverge doctor [--modes] [--check-config] [--tools] "
              "[--invariants] [--all]")
        return 2
    if cannot:
        return 2
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())