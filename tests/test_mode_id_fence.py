"""Fence tripwire for the AC -> Swarm rename.

Fails if a legacy AC identifier appears in any tracked file outside the
fenced/historic/alias set. Allowlist = exactly the files that carry legacy
ids today by design (alias fixtures, the fence registry docs, and the three
tests that pin legacy-named evidence points). Do not widen casually."""
import subprocess

ALLOW = (
    "docs/MODE_NAMING.md",
    "docs/modes/RENAME_MAP.md",
    "docs/CAPABILITIES.md",
    "docs/FEATURE_OVERVIEW_v98.md",
    "docs/check_feature_overview_v98.py",
    "adverge/modes/aliases.py",
    "gui/frontend/shell/pf-registry.js",
    "scripts/ui_contract_test.mjs",
    "tests/test_mode_aliases.py",
    "tests/test_modes.py",
    "tests/test_subsystems_payload.py",
    "tests/test_mode_id_fence.py",
)

def _root():
    return subprocess.run(["git","rev-parse","--show-toplevel"],capture_output=True,text=True).stdout.strip()

def tracked_files_with_legacy_ids():
    pat = r"\b(no_ac|partial_ac|full_ac|main_sidekick_ac|sidekick_ac|llm_verifier_ac|reviewer_ac|batch_ac|rsi_ac|system_ac)\b"
    out = subprocess.run(["git","grep","-l","-E",pat,"--","."],capture_output=True,text=True,cwd=_root())
    return [l for l in out.stdout.splitlines() if l.strip()]

def is_allowed(path):
    # The four-root layout commits these files under development/code; compare
    # against the historical root-relative name so one allowlist serves both.
    relative = path[len("development/code/"):] if path.startswith("development/code/") else path
    if relative in ALLOW:
        return True
    fenced_prefixes = ("design/specs/", "FOUNDATIONS/", "reports/")
    return relative.startswith(fenced_prefixes)

def test_legacy_ids_only_in_fence_or_aliases():
    offenders = [f for f in tracked_files_with_legacy_ids() if not is_allowed(f)]
    assert offenders == [], f"legacy mode ids outside fence/aliases: {offenders}"
