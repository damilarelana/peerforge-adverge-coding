#!/usr/bin/env python3
"""PeerForge Adverge — scripts/verify_ui_contract.py

Static verification that the frontend shell files honor the UI contract from
Part 341 (§341.11) and Part 347 (§347.3, §347.4, §347.12.1). These are
build-time checks, not runtime tests. The corresponding runtime assertions
live in `scripts/ui_contract_test.mjs`.

Usage: python3 scripts/verify_ui_contract.py [--strict]
Exit code is non-zero when any check fails; --json writes machine-readable
output to stdout.

No placeholders. No skeleton output. Every failure is a real file + line
reference.
"""
import argparse
import json
import os
import re
import sys

# ------------------------------------------------------------------ paths
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SHELL_DIR = os.path.join(ROOT, "gui", "frontend", "shell")
SURFACES_DIR = os.path.join(ROOT, "gui", "frontend", "surfaces")
COMPONENTS_DIR = os.path.join(ROOT, "gui", "frontend", "components")
SCAN_DIRS = (SHELL_DIR, SURFACES_DIR, COMPONENTS_DIR)

SURFACE_IDS = ["overview", "work", "sources", "review", "runs",
               "quality", "cost", "settings"]
PROVENANCE_KINDS = {"measured", "derived", "config", "remote", "missing"}
HINT_MAX = 80

# A registered sub-view without a handler is a dead destination: the nav can
# reach it but the surface renders something else. Declared here rather than
# inferred, because a generic fallback branch is legitimate in other surfaces.
SUB_HANDLERS = {
    "sources": ("surface-sources.js", ["library", "add", "patterns"]),
    "settings": ("surface-settings.js", ["appearance", "behaviour", "advanced", "data", "about"]),
}

# ------------------------------------------------------------------ checks
CANONICAL_IDS = {
    "pf-shell", "pf-nav", "pf-surface-host", "pf-statusbar",
    "pf-help-drawer", "pf-skip-link"
}
CANONICAL_PALETTE = {
    # Part 362 §362.3.1 — the build palette (dark and light).
    "#0F0F1A", "#151520", "#1A1A2E", "#0B0B12", "#1B1B30",
    "#30363D", "#3D444D", "#F8F8F2", "#8B949E", "#7D8590",
    "#58A6FF", "#3FB950", "#F1FA8C", "#F85149", "#BD93F9", "#39D2C0",
    "#F6F6FA", "#FFFFFF", "#ECECF2", "#E4E4EE", "#C9C9D8",
    "#A0A0B8", "#4A4A60", "#6A6A80", "#62627A", "#0B5FBF", "#6E5200",
    "#5B3D9E", "#1F6B3A", "#B3261E", "#0A6E66",
    "#999999", "#000000",
    # Provenance-only tokens retained from the v9.9 table. They may appear in
    # historical comments, never in a build rule.
    "#4DD0E1", "#FFB74D", "#0A0A12", "#22223A", "#30364A",
    "#4A5068", "#B9BDCE", "#878CA3", "#7FD99A", "#FF6E6E",
    "#00707C", "#8A5200", "#0B0B14", "#63DCEB"
}
FORBIDDEN_SYNTAX = ["innerHTML", "eval(", "new Function(", "document.write"]
REQUIRED_CSS_SELECTORS = [
    ":focus-visible", "[data-autofocus]", "data-reduced-motion",
    ".pf-statusbar", ".pf-surface-host"
]


def file_lines(path):
    if path is None:
        return []
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read().splitlines()


def find_file(filename):
    for root_dir in SCAN_DIRS:
        full = os.path.join(root_dir, filename)
        if os.path.isfile(full):
            return full
        if root_dir == SHELL_DIR:
            # Some files live in surfaces; try there explicitly
            alt = os.path.join(SURFACES_DIR, filename)
            if os.path.isfile(alt):
                return alt
    return None


def check_forbidden_syntax():
    failures = []
    targets = []
    for root_dir in SCAN_DIRS:
        if not os.path.isdir(root_dir):
            continue
        for entry in os.listdir(root_dir):
            if entry.endswith(".js"):
                targets.append(os.path.join(root_dir, entry))
    for path in sorted(targets):
        lines = file_lines(path)
        for idx, line in enumerate(lines, start=1):
            basename_raw = os.path.basename(path)
            basename_root = basename_raw.replace("pf-", "").split(".")[0] if basename_raw.startswith("pf-") else basename_raw
            if basename_raw == "pf-dom.js" and (line.startswith("*") or line.startswith(" *")):
                # Prohibition documentation in pf-dom.js; skip all token hits.
                if "innerHTML" in line or "eval(" in line or "new Function" in line:
                    continue
            for token in FORBIDDEN_SYNTAX:
                if token in line:
                    failures.append({
                        "file": os.path.basename(path),
                        "line": idx,
                        "snippet": line.strip()[:120],
                        "reason": f"forbidden syntax token: {token}"
                    })
    return failures


def check_required_ids():
    failures = []
    files = [os.path.join(SHELL_DIR, f) for f in os.listdir(SHELL_DIR) if f.endswith(".js")]
    # shell + registry are authoritative for the IDs
    registry_path = os.path.join(SHELL_DIR, "pf-registry.js")
    if not os.path.isfile(registry_path):
        failures.append({"reason": "pf-registry.js missing; required IDs cannot be verified"})
    # The 8 surfaces, the 7 AC modes, the 3 capability ids and not-found are the
    # canonical id set. A capability id stays in the file (legacy links and the
    # capability panel), so presence is still required.
    expected_ids = {
        "overview", "work", "sources", "review", "runs", "quality", "cost", "settings",
        "not-found",
        "swarm_solo", "swarm_relay", "swarm_sequential", "swarm_convergence",
        "swarm_sidekick", "swarm_verifier", "swarm_reviewer", "swarm_batch",
        "swarm_rsi", "swarm_system",
    }
    content = ""
    if os.path.isfile(registry_path):
        content = open(registry_path, "r", encoding="utf-8").read()
    for sid in expected_ids:
        if sid not in content:
            failures.append({"reason": f"expected id '{sid}' not present in registry"})
    return failures


def check_palette():
    failures = []
    # Scan all .js and .css files; every literal hex used for colour must be in palette
    targets = []
    for root_dir in (SHELL_DIR, SURFACES_DIR):
        for entry in os.listdir(root_dir) if os.path.isdir(root_dir) else []:
            pass  # handled below
        # Actually just scan files directly
    files = []
    for root_dir in SCAN_DIRS:
        if os.path.isdir(root_dir):
            for entry in os.listdir(root_dir):
                if entry.endswith((".js", ".css")):
                    files.append(os.path.join(root_dir, entry))
    for path in sorted(files):
        lines = file_lines(path)
        for idx, line in enumerate(lines, start=1):
            # Hex colour literals like #RRGGBB or #RGB; ignore data URIs / UUID-ish patterns
            import re
            candidates = re.findall(r"#[0-9A-Fa-f]{3}\b|#[0-9A-Fa-f]{6}\b", line)
            for hex_literal in candidates:
                if hex_literal.upper() not in {p.upper() for p in CANONICAL_PALETTE}:
                    failures.append({
                        "file": os.path.basename(path),
                        "line": idx,
                        "snippet": hex_literal,
                        "reason": "stray colour literal; palette must be canonical"
                    })
    return failures


def check_css_focus():
    failures = []
    css_path = find_file("shell.css")
    if css_path is None:
        failures.append({"reason": "shell.css not found; :focus-visible cannot be verified"})
        return failures
    content = open(css_path, "r", encoding="utf-8").read()
    for selector in REQUIRED_CSS_SELECTORS:
        if selector not in content:
            failures.append({"reason": f"required CSS selector '{selector}' missing from shell.css"})
    return failures


def check_no_placeholders():
    # Placeholder gate is now handled by register; this static check verifies
    # no raw TODO/FIXME/PLACEHOLDER fragments remain in surfaces.
    failures = []
    targets = []
    for root_dir in SCAN_DIRS:
        if not os.path.isdir(root_dir):
            continue
        for entry in os.listdir(root_dir):
            if entry.endswith(".js"):
                targets.append(os.path.join(root_dir, entry))
    for path in sorted(targets):
        lines = file_lines(path)
        for idx, line in enumerate(lines, start=1):
            # Skip the registry's own registered-fragment rows (they contain these words intentionally)
            basename = os.path.basename(path)
            for word in ("PLACEHOLDER", "TODO", "FIXME", "TBD"):
                # Skip registered fragment lines which explicitly contain these words
                if basename == "pf-registry.js" and (f"{word}-" in line or word in line):
                    # Registry rows are intentionally registered fragments; skip them
                    # unless they appear as unregistered bare tokens outside the fragment table
                    if word + "-" in line:
                        continue
                if word in line:
                    failures.append({
                        "file": basename,
                        "line": idx,
                        "snippet": line.strip()[:120],
                        "reason": f"raw fragment token '{word}' present outside registered fragments"
                    })
    return failures


def _js_files():
    files = []
    for root_dir in SCAN_DIRS:
        if not os.path.isdir(root_dir):
            continue
        for entry in os.listdir(root_dir):
            if entry.endswith(".js"):
                files.append(os.path.join(root_dir, entry))
    return sorted(files)


def check_surface_register():
    """Part 347 §347.2.1 / CHK-661: exactly eight surfaces, in register order."""
    path = os.path.join(SHELL_DIR, "pf-registry.js")
    if not os.path.isfile(path):
        return [{"reason": "pf-registry.js missing; the surface register cannot be read"}]
    text = open(path, "r", encoding="utf-8").read()
    start = text.find("var SURFACES = [")
    end = text.find("\n  ];", start)
    if start < 0 or end < 0:
        return [{"reason": "cannot locate the SURFACES register in pf-registry.js"}]
    ids = re.findall(r'\n\s*id: "([a-z][a-z0-9-]*)"', text[start:end])
    if ids != SURFACE_IDS:
        return [{"reason": "surface register is %r; expected %r (order is normative)"
                           % (ids, SURFACE_IDS)}]
    return []


def check_hint_lengths():
    """Part 347 §347.4.1 / CHK-665: one sentence, eighty characters at most."""
    failures = []
    pattern = re.compile(r'(?:dom\.hint|K\.hint)\([^,]+,\s*"((?:[^"\\]|\\.)*)"')
    for path in _js_files():
        for idx, line in enumerate(file_lines(path), start=1):
            for match in pattern.finditer(line):
                message = match.group(1)
                if len(message) > HINT_MAX:
                    failures.append({
                        "file": os.path.basename(path),
                        "line": idx,
                        "snippet": message[:120],
                        "reason": "hint exceeds %d characters (%d)" % (HINT_MAX, len(message))
                    })
    return failures


def check_provenance_values():
    """Part 347 §347.3.4 / CHK-672: five permitted provenance kinds, no others."""
    failures = []
    pattern = re.compile(r'provenance\(ctx,\s*"([^"]*)"')
    for path in _js_files():
        for idx, line in enumerate(file_lines(path), start=1):
            for match in pattern.finditer(line):
                kind = match.group(1)
                if kind not in PROVENANCE_KINDS:
                    failures.append({
                        "file": os.path.basename(path),
                        "line": idx,
                        "snippet": kind,
                        "reason": "provenance kind outside the five permitted values"
                    })
    return failures


def check_sub_handlers():
    """Part 347 §347.2.2 / CHK-664: every registered sub-view has a handler."""
    failures = []
    for surface, (filename, subs) in SUB_HANDLERS.items():
        path = os.path.join(SURFACES_DIR, filename)
        if not os.path.isfile(path):
            failures.append({"reason": "expected surface module missing: " + filename})
            continue
        text = open(path, "r", encoding="utf-8").read()
        for sub in subs:
            if ('"%s"' % sub) not in text:
                failures.append({
                    "file": filename,
                    "reason": "registered sub-view '%s' of '%s' has no handler" % (sub, surface)
                })
    return failures


#: The AC selector, in canonical order. The seven historical AC modes are
#: followed by the opt-in AMS phased structure (PART 488).
CANONICAL_MODES = ("swarm_solo", "swarm_relay", "swarm_sequential", "swarm_convergence",
                   "swarm_sidekick", "swarm_verifier", "swarm_reviewer",
                   "swarm_phased", "swarm_tasktree")

#: The integral capabilities (Part 394). They keep legacy mode ids so links and
#: CLI spellings resolve, but they are not AC modes and are not selector rows.
CANONICAL_CAPABILITIES = (("swarm_batch", "batch", "Batch"),
                          ("swarm_rsi", "rsi", "RSI"),
                          ("swarm_system", "system", "System"))


def check_mode_registry():
    """Part 394 / Part 2 / Part 15.3: the AC selector, each mode with a hint.

    The seven historical AC modes include the v1.5 chain mode
    `swarm_sequential`, which is registered in the same normative array so the
    Work route, the composer select, and the help drawer agree. The opt-in AMS
    phased mode follows them (PART 488). The order is normative: the chain mode
    sits after relay, before the every-phase modes. Batch, RSI and System are
    capabilities (checked below), never mode rows.
    """
    failures = []
    registry = find_file("pf-registry.js")
    if registry is None:
        return [{"reason": "pf-registry.js not found; the mode registry cannot be verified"}]
    text = open(registry, "r", encoding="utf-8").read()
    entries = re.findall(r'\{ id: "([a-z_]+)", label: "([^"]+)",(?: ac: (?:true|false),)? note: "([^"]*)" \}', text)
    ids = [e[0] for e in entries]
    if len(entries) != len(CANONICAL_MODES):
        failures.append({"file": "pf-registry.js",
                         "reason": f"{len(entries)} AC modes registered "
                                   f"(Part 394 plus PART 488 says {len(CANONICAL_MODES)})"})
    if tuple(ids) != CANONICAL_MODES:
        failures.append({"file": "pf-registry.js",
                         "reason": f"mode ids differ from the canonical selector: {ids}"})
    for mode_id, label, note in entries:
        if not note.strip():
            failures.append({"file": "pf-registry.js", "reason": f"mode {mode_id} has an empty hint"})
        if len(note) > 80:
            failures.append({"file": "pf-registry.js",
                             "reason": f"mode {mode_id} hint is {len(note)} chars (budget 80)"})
    for banned in ("endurance_ac", "counterexample_ac"):
        if re.search(rf'id: "{banned}"', text):
            failures.append({"file": "pf-registry.js", "reason": f"{banned} is registered as a mode"})

    capabilities = re.findall(
        r'\{ id: "([a-z_]+)", capability: "([a-z_]+)", label: "([^"]+)",',
        text)
    if tuple(capabilities) != CANONICAL_CAPABILITIES:
        failures.append({"file": "pf-registry.js",
                         "reason": f"capability rows differ from the canonical three: {capabilities}"})
    for mode_id, capability, label in capabilities:
        if mode_id in ids:
            failures.append({"file": "pf-registry.js",
                             "reason": f"{mode_id} is registered as both an AC mode and a capability"})
        if f"adverge run --capability {capability}" not in text:
            failures.append({"file": "pf-registry.js",
                             "reason": f"capability {mode_id} does not name its entry point"})
    return failures


def check_agent_membership():
    """Part 348 §348.11 / CHK-695: one agents cell and one AGENTS region.

    Static checks only: the cell id and its warn wiring exist, the region exists
    with a purpose line inside the 120-character budget, the membership endpoint
    is the one the region reads, and no ninth surface has been added.
    """
    failures = []
    statusbar = find_file("pf-statusbar.js")
    if statusbar is None:
        failures.append({"reason": "pf-statusbar.js not found; the agents cell cannot be verified"})
    else:
        text = open(statusbar, "r", encoding="utf-8").read()
        # Existence, not call shape: `cell("agents")`, `cell("agents", ...)`
        # and `liveCellNode("agents", ...)` all create the one cell this check
        # is about. Requiring one exact spelling made the check fail on a
        # refactor that preserved the contract.
        if not re.search(r'cell\("agents"', text):
            failures.append({"file": "pf-statusbar.js", "reason": "no agents cell is created"})
        if "agentsWarn" not in text:
            failures.append({"file": "pf-statusbar.js", "reason": "the agents cell has no warn state"})
        if "(stale)" not in text:
            failures.append({"file": "pf-statusbar.js", "reason": "the agents cell has no stale rendering"})

    runs = os.path.join(SURFACES_DIR, "surface-runs.js")
    if not os.path.isfile(runs):
        failures.append({"reason": "surface-runs.js not found; the AGENTS region cannot be verified"})
    else:
        text = open(runs, "r", encoding="utf-8").read()
        if "agentsPanel" not in text or '"AGENTS"' not in text:
            failures.append({"file": "surface-runs.js", "reason": "no AGENTS region is rendered"})
        if "/membership/" not in text:
            failures.append({"file": "surface-runs.js", "reason": "the AGENTS region does not read the membership route"})
        for message in re.findall(r'purpose: "((?:[^"\\]|\\.)*)"', text):
            if len(message) > 120:
                failures.append({"file": "surface-runs.js",
                                 "snippet": message[:80],
                                 "reason": "purpose line exceeds 120 characters (%d)" % len(message)})
        columns = re.findall(r'\{ key: "([a-z_]+)", label: "([A-Za-z]+)"', text)
        agent_cols = [c for c in columns if c[1] in ("Member", "Harness", "Route", "State", "Axis", "Since", "Source")]
        if len(agent_cols) > 6:
            failures.append({"file": "surface-runs.js",
                             "reason": "AGENTS region declares %d columns at rest (budget 6)" % len(agent_cols)})
    return failures


INVENTORY = {
    # PART 380: the theme resolver is the eleventh shipped shell script. It is a
    # classic script loaded synchronously from index.html's <head> because the
    # shell's CSP (`script-src 'self'`, no `unsafe-inline`) forbids the inline
    # script it replaced. §354.2's closed count of 33 already included it; the
    # list here (and §354.2's shell list) was one path short.
    "gui/frontend/shell/pf-theme-boot.js",
    "gui/frontend/shell/pf-dom.js", "gui/frontend/shell/pf-store.js",
    "gui/frontend/shell/pf-registry.js", "gui/frontend/shell/pf-router.js",
    "gui/frontend/shell/pf-focus.js", "gui/frontend/shell/pf-error-boundary.js",
    "gui/frontend/shell/pf-statusbar.js", "gui/frontend/shell/pf-help-drawer.js",
    "gui/frontend/shell/pf-shell.js", "gui/frontend/shell/pf-boot.js",
    "gui/frontend/surfaces/surface-overview.js", "gui/frontend/surfaces/surface-work.js",
    "gui/frontend/surfaces/surface-sources.js", "gui/frontend/surfaces/surface-review.js",
    "gui/frontend/surfaces/surface-runs.js", "gui/frontend/surfaces/surface-quality.js",
    "gui/frontend/surfaces/surface-cost.js", "gui/frontend/surfaces/surface-settings.js",
    "gui/frontend/surfaces/surface-not-found.js", "gui/frontend/surfaces/surface-kit.js",
    "gui/frontend/components/pf-ingest.js", "gui/frontend/components/pf-providers.js",
    "gui/frontend/components/pf-stage-strip.js",
    "gui/frontend/blast-radius-rings.js", "gui/frontend/cognitive-load.js",
    "gui/frontend/experiment-tree.js", "gui/frontend/metric-layers.js",
    "gui/frontend/overlay-panel.js", "gui/frontend/pareto-view.js",
    "gui/frontend/time-travel.js", "gui/frontend/shell/shell.css", "index.html",
}


def check_frontend_inventory():
    """T-UX-31 / INV-5198: the frontend is exactly the 33 files §354.2 closes."""
    failures = []
    for rel in sorted(INVENTORY):
        if not os.path.isfile(os.path.join(ROOT, rel)):
            failures.append({"reason": "inventory file missing: " + rel})
    found = set()
    for dirpath, _dirs, files in os.walk(os.path.join(ROOT, "gui", "frontend")):
        for name in files:
            found.add(os.path.relpath(os.path.join(dirpath, name), ROOT).replace(os.sep, "/"))
    for extra in sorted(found - INVENTORY):
        failures.append({"reason": "file outside the closed inventory: " + extra})
    return failures


def check_no_status_badge():
    """T-UX-30 / INV-5197: no badge, no second status bar, no Part id at Rest."""
    failures = []
    files = list(_js_files()) + [os.path.join(SHELL_DIR, "shell.css"), os.path.join(ROOT, "index.html")]
    forbidden = [("pf-mrc-badge", "an MRC badge is rendered"),
                 ("v96-statusbar", "a second status bar is declared"),
                 ('title="PART', "a tooltip is a Part number")]
    for path in files:
        if not os.path.isfile(path):
            continue
        text = open(path, "r", encoding="utf-8", errors="ignore").read()
        for needle, reason in forbidden:
            if needle in text:
                failures.append({"file": os.path.basename(path), "reason": reason})
    return failures


MANDATORY_HINTS = [
    "Accepts this item; the run continues with it as accepted",
    "Rejects this item; the reason is recorded with it",
    "Accepts the selected items; you are asked to confirm the count",
    "Sets a soft ceiling; a warning at 90%, never an automatic stop",
    "Removes the ceiling; spend is still recorded",
    "Stops the run; the draft and its evidence are kept",
    "Deletes preferences and cached data here; runs and sources are kept",
]


def check_mandatory_hints():
    """T-UX-28 / INV-5195: every existing mandatory-class control carries its hint.

    The eighth row (the overlays layer toggle) has no control in this tree:
    overlay-panel.js is a REFERENCE-ONLY skeleton, so there is nothing to hint
    yet. The check asserts the seven controls that exist, and that the eighth
    file stays the skeleton it claims to be.
    """
    failures = []
    text = "".join(open(f, "r", encoding="utf-8", errors="ignore").read() for f in _js_files())
    for hint in MANDATORY_HINTS:
        if hint not in text:
            failures.append({"reason": "mandatory-class control has no hint: " + hint})
    overlay = os.path.join(ROOT, "gui", "frontend", "overlay-panel.js")
    if os.path.isfile(overlay):
        head = open(overlay, "r", encoding="utf-8", errors="ignore").read(400)
        if "REFERENCE-ONLY" not in head:
            failures.append({"file": "overlay-panel.js",
                             "reason": "overlay layer is now executable but carries no hint"})
    return failures


SPEC_CANDIDATES = (
    os.path.join(ROOT, "design", "specs", "peerforge-adverge-v9.10-spec.md"),
    os.path.join(ROOT, "..", "..", "design", "specs", "peerforge-adverge-v9.10-spec.md"),
)
SPEC_PATH = next((path for path in SPEC_CANDIDATES if os.path.isfile(path)),
                 SPEC_CANDIDATES[0])


def _spec():
    return open(SPEC_PATH, "r", encoding="utf-8", errors="ignore").read()


def _front():
    return "".join(open(f, "r", encoding="utf-8", errors="ignore").read() for f in _js_files())


def _has(text, needles, label):
    return [{"reason": label + ": missing " + n} for n in needles if n not in text]


def check_advanced_tabs():
    """T-UX-05 / INV-5174: Advanced is three tabs, one group visible."""
    spec, front = _spec(), _front()
    fails = _has(spec, ["Advanced — three tabs", "?tab=", "engine", "sources", "platform"], "spec")
    fails += _has(front, ["ADVANCED_GROUPS", "function advanced()"], "frontend")
    return fails


def check_pattern_methods():
    """T-UX-06 / INV-5175: six selectors, never a finding, never in the digest."""
    spec = _spec()
    return _has(spec, ["heading", "list", "quote", "code-block", "table", "figure-caption",
                       "never enter `REFERENCE_DIGEST`"], "spec")


def check_observability_homes():
    """T-UX-07 / INV-5176: every metric family has one canonical home."""
    spec = _spec()
    return _has(spec, ["The family map", "exactly one canonical home", "#/cost/today", "#/quality/invariants"], "spec")


def check_curated_discovered():
    """T-UX-08 / INV-5177: two tabs, explicit one-way promotion."""
    spec, front = _spec(), _front()
    fails = _has(spec, ["**Curated**", "**Discovered**", "one-way"], "spec")
    fails += _has(front, ["curated", "discovered"], "frontend")
    return fails


def check_hint_contract():
    """T-UX-12 / INV-5181: hints are <=80, focus-reachable, aria-describedby."""
    front = _front() + open(os.path.join(SHELL_DIR, "pf-dom.js"), "r", encoding="utf-8").read()
    fails = _has(front, ["aria-describedby", "data-hint", "maxlength", "Escape"], "frontend")
    # every hint literal in the tree is checked by check_hint_lengths()
    return fails


def check_workspace_test():
    """T-UX-14 / INV-5183: a four-region page fails unless it is a workspace."""
    spec = _spec()
    return _has(spec, ["workspace test", "all three conditions", "a capability with two homes"], "spec")


def check_nested_scroll():
    """T-UX-15 / INV-5184: sticky header, no nested scroll composition."""
    css = open(os.path.join(SHELL_DIR, "shell.css"), "r", encoding="utf-8").read()
    fails = _has(css, ["position: sticky", "pf-table-scroll"], "css")
    if ".pf-region {" in css and "overflow: auto" in css.split(".pf-region {", 1)[1].split("}", 1)[0]:
        fails.append({"reason": "a .pf-region scrolls internally"})
    return fails


def check_providers_chip():
    """T-UX-16 / INV-5185: the chip is conditional, worded, and linked."""
    front = _front()
    return _has(front, ["providersShow", "providers/updated", "#/settings/providers?tab=checks"], "frontend")


def check_map_totality():
    """T-UX-17 / INV-5186: the workspace map names every surface sub."""
    spec = _spec()
    map_start = spec.index("## 349.3 The workspace map")
    mapping = spec[map_start:spec.index("## 349.4 Overview")]
    # Quality and Cost are mapped as wildcards (§349.3 uses #/quality/<sub>);
    # the check accepts the wildcard as coverage of every sub, which is what
    # "one home per capability" means there.
    required = ["library", "add", "patterns", "queue", "history", "conversations",
                "all", "graph", "experiments", "time-travel", "#/quality/<sub>",
                "#/cost/<sub>", "#/work/<mode>", "appearance", "behaviour",
                "providers", "data", "advanced", "about", "activity", "fleet"]
    return [{"reason": "workspace map omits sub " + sub} for sub in required if sub not in mapping]


def check_help_numbers():
    """T-UX-18 / INV-5187: the numbers topic exists and names every family."""
    spec, front = _spec(), _front()
    fails = _has(spec, ["help-numbers", "Where the numbers live"], "spec")
    fails += _has(front, ["help-numbers"], "frontend")
    return fails


def check_provider_form():
    """Part 363 / INV-5319: the one provider form has a write-only key seam."""
    text = open(os.path.join(COMPONENTS_DIR, "pf-providers.js"), "r", encoding="utf-8").read()
    fails = _has(text, ["Third-party provider", "Custom model API",
                        "Fetch available models", "Free only",
                        "type: \"password\"", "autocomplete: \"new-password\""],
                 "provider form")
    if "export " in text:
        fails.append({"reason": "the old export-line step survived"})
    return fails


def check_run_files():
    """T-UX-23 / INV-5190: Files lists what the run read."""
    text = open(os.path.join(SURFACES_DIR, "surface-work.js"), "r", encoding="utf-8").read()
    return _has(text, ["FILES THIS RUN READS", "Files this run reads", "run-source"], "work")


def check_ledger():
    """T-UX-24 / INV-5191: five columns, newest first, capped."""
    text = open(os.path.join(SURFACES_DIR, "surface-work.js"), "r", encoding="utf-8").read()
    return _has(text, ["ledgerRows", "newest first", "label: \"Severity\"", "label: \"Ref\""], "work")


def check_hint_inventory_closed():
    """T-UX-25 / INV-5192: the ingest inventory is a closed set."""
    text = open(os.path.join(COMPONENTS_DIR, "pf-ingest.js"), "r", encoding="utf-8").read()
    return _has(text, ["One URL per line", "Choose reading list", "Fetch page text now",
                       "Stage links"], "ingest")


def check_console_inspector():
    """T-UX-54 / INV-5306: one shell-owned, typed, collapsible inspector."""
    css = open(os.path.join(SHELL_DIR, "shell.css"), "r", encoding="utf-8").read()
    shell = open(os.path.join(SHELL_DIR, "pf-shell.js"), "r", encoding="utf-8").read()
    fails = _has(css, ["var(--pf-inspector-w)", "[data-inspector=\"closed\"]",
                       ".pf-inspector", ".pf-insp__flow"], "css")
    fails += _has(shell, ['id: "pf-inspector"', '"Provenance"', '"Boundary"',
                          '"Scope"', '"Flow"', '"Health"', '"Latest"',
                          'ctx.inspect'], "shell")
    host_at = shell.find('id: "pf-surface-host"')
    inspector_at = shell.find('id: "pf-inspector"')
    if host_at < 0 or inspector_at < 0 or inspector_at < host_at:
        fails.append({"reason": "the inspector is not declared after the surface host"})
    return fails


def check_console_information_architecture():
    """T-UX-47 / INV-5299: placement matrix and chain have a code mirror."""
    spec = _spec()
    registry = open(os.path.join(SHELL_DIR, "pf-registry.js"),
                    "r", encoding="utf-8").read()
    fails = _has(spec, ["## 362.11 Information architecture",
                        "### 362.11.1 The placement test",
                        "### 362.11.3 The placement matrix",
                        "### 362.11.4 The feature-chain map",
                        "## 362.13 Cross-surface chaining"], "spec")
    fails += _has(registry, ["boundary:", "reads:", "writes:",
                             'var FLOW_ORDER = ["sources", "work", "runs", "review", "quality", "cost"]',
                             "FLOW_LINKS"], "registry")
    for surface in SURFACE_IDS:
        if surface + ": {" not in registry:
            fails.append({"reason": "surface metadata missing for " + surface})
    return fails


def check_console_projection():
    """T-UX-49 / INV-5301: one read-only, authenticated projection."""
    service = open(os.path.join(ROOT, "gui", "backend", "main.py"),
                   "r", encoding="utf-8").read()
    overview = open(os.path.join(SURFACES_DIR, "surface-overview.js"),
                    "r", encoding="utf-8").read()
    fails = _has(service, ['@app.get("/api/v3/observability")',
                           "Depends(require_api_key)", "bucket_minutes",
                           "_task_event_rows", "_generated_files"], "service")
    if '@app.post("/api/v3/observability"' in service:
        fails.append({"reason": "the projection endpoint must be read-only"})
    fails += _has(overview, ["/observability?limit=200&window_minutes=1440&bucket_minutes=60",
                             "DATA FLOW", "EVENT TIMELINE", "RUN JOBS",
                             "EVENT LEDGER", "HEALTH CHECKS", "ARTEFACTS",
                             "K.flow", "K.timeline", "K.checks", "K.ledger"], "overview")
    return fails


def check_console_workbench_delegation():
    """T-UX-55 / INV-5307: scope + focus; the inspector is shell-owned."""
    fails = []
    for name in ("surface-runs.js", "surface-review.js",
                 "surface-sources.js", "surface-settings.js"):
        path = os.path.join(SURFACES_DIR, name)
        text = open(path, "r", encoding="utf-8").read()
        if "context:" in text:
            fails.append({"file": name,
                          "reason": "the surface still renders an inline context pane"})
        if "ctx.inspect" not in text:
            fails.append({"file": name,
                          "reason": "the surface does not feed the shell inspector"})
    return fails


def check_console_cli_parity():
    """T-UX-57 / INV-5309: the terminal clients render the same projection."""
    cli = open(os.path.join(ROOT, "adverge", "cli.py"),
               "r", encoding="utf-8").read()
    tui_path = os.path.join(ROOT, "adverge", "tui.py")
    fails = _has(cli, ['add_parser("observability"', 'add_parser("tui"',
                       "_observability_text", "/observability?limit=",
                       "Event density"], "cli")
    if not os.path.isfile(tui_path):
        fails.append({"reason": "adverge/tui.py is missing"})
    else:
        tui = open(tui_path, "r", encoding="utf-8").read()
        fails += _has(tui, ["render_frame", "INSPECTOR", "SURFACES",
                            "/observability?limit=", "--once"],
                      "tui")
    spec = _spec()
    fails += _has(spec, ["### 362.15.3 TUI", "`adverge tui`",
                         "read-only", "superseded"], "spec")
    return fails


def check_console_registered_subviews():
    """T-UX-59: a registered Review sub-view is not a dead destination."""
    review = open(os.path.join(SURFACES_DIR, "surface-review.js"),
                  "r", encoding="utf-8").read()
    service = open(os.path.join(ROOT, "gui", "backend", "main.py"),
                   "r", encoding="utf-8").read()
    fails = _has(review, ['"conversations"', "/conversations?limit=100",
                          "renderConversations", "AgentsView"], "review")
    fails += _has(service, ['@app.get("/api/v3/conversations"',
                            "AgentsView database not found"], "service")
    settings = open(os.path.join(SURFACES_DIR, "surface-settings.js"),
                    "r", encoding="utf-8").read()
    fails += _has(settings, ["ADVANCED_TABS", "advancedGroup",
                             "state.advancedTab"], "settings")
    return fails


def check_console_qa_hardening():
    """T-UX-59..64: the manual-QA fixes are normative and still in code."""
    spec = _spec()
    css = open(os.path.join(SHELL_DIR, "shell.css"), "r", encoding="utf-8").read()
    service = open(os.path.join(ROOT, "gui", "backend", "main.py"),
                   "r", encoding="utf-8").read()
    work = open(os.path.join(SURFACES_DIR, "surface-work.js"),
                "r", encoding="utf-8").read()
    sources = open(os.path.join(SURFACES_DIR, "surface-sources.js"),
                   "r", encoding="utf-8").read()
    settings = open(os.path.join(SURFACES_DIR, "surface-settings.js"),
                    "r", encoding="utf-8").read()
    ingest = open(os.path.join(COMPONENTS_DIR, "pf-ingest.js"),
                  "r", encoding="utf-8").read()
    fails = _has(spec, ["## 362.20 Manual-QA hardening", "INV-5316",
                        "CHK-855", "T-UX-64"], "spec")
    fails += _has(css, ["display: table-cell", "minmax(96px, 1fr)",
                        "button.pf-chip"], "css")
    if "font-size: 7px" in css or "font-size: 12px" in css:
        fails.append({"file": "shell.css",
                      "reason": "stray 7px/12px text size outside the token scale"})
    if "font-size: 22px" in css:
        fails.append({"file": "shell.css",
                      "reason": "stray 22px h1 fallback outside the token scale"})
    tab_rule = css.split("\n.pf-tab {", 1)[1].split("}", 1)[0]
    if "font-size: var(--pf-fs-data)" not in tab_rule:
        fails.append({"file": "shell.css", "reason": "tab does not use --pf-fs-data"})
    for rule, token in ((".pf-badge {", "--pf-fs-micro"),
                        (".pf-field__state {", "--pf-fs-micro"),
                        (".pf-provider-card__key {", "--pf-fs-micro")):
        body = css.split(rule, 1)[1].split("}", 1)[0]
        if f"font-size: var({token})" not in body:
            fails.append({"file": "shell.css", "reason": rule + " does not use " + token})
    fails += _has(service, ["task_description exceeds 20,000 characters",
                            "title exceeds 200 characters",
                            "body exceeds 200,000 characters",
                            '"bulk": True', 'return _state_dir() / "budget.json"',
                            "AgentsView database not found"], "service")
    fails += _has(work, ["state.pickerNode = null", 'data-check="description"',
                         "function closeLive()"], "work")
    fails += _has(sources, ['state.notice = "Saved.";', "loadLibrary();"], "sources")
    fails += _has(settings, ["ADVANCED_TABS", "state.advancedGroup", "scalarSave"], "settings")
    fails += _has(ingest, ["out.data.ok === false", "rejected[0].reason",
                           'label: "Reason"'], "ingest")
    return fails


def main():
    parser = argparse.ArgumentParser(description="UI contract static verifier")
    parser.add_argument("--json", action="store_true", default=False)
    parser.add_argument("--strict", action="store_true", default=False)
    args = parser.parse_args()

    results = {
        "forbidden_syntax": check_forbidden_syntax(),
        "required_ids": check_required_ids(),
        "palette_literals": check_palette(),
        "focus_css": check_css_focus(),
        "placeholders": check_no_placeholders(),
        "surface_register": check_surface_register(),
        "hint_lengths": check_hint_lengths(),
        "provenance_values": check_provenance_values(),
        "sub_handlers": check_sub_handlers(),
        "agent_membership": check_agent_membership(),
        "mode_registry": check_mode_registry(),
        "frontend_inventory": check_frontend_inventory(),
        "no_status_badge": check_no_status_badge(),
        "mandatory_hints": check_mandatory_hints(),
        "advanced_tabs": check_advanced_tabs(),
        "pattern_methods": check_pattern_methods(),
        "observability_homes": check_observability_homes(),
        "curated_discovered": check_curated_discovered(),
        "hint_contract": check_hint_contract(),
        "workspace_test": check_workspace_test(),
        "nested_scroll": check_nested_scroll(),
        "providers_chip": check_providers_chip(),
        "map_totality": check_map_totality(),
        "help_numbers": check_help_numbers(),
        "setup_panel": check_provider_form(),
        "run_files": check_run_files(),
        "ledger": check_ledger(),
        "hint_inventory_closed": check_hint_inventory_closed(),
        "console_inspector": check_console_inspector(),
        "console_information_architecture": check_console_information_architecture(),
        "console_projection": check_console_projection(),
        "console_workbench_delegation": check_console_workbench_delegation(),
        "console_cli_parity": check_console_cli_parity(),
        "console_registered_subviews": check_console_registered_subviews(),
        "console_qa_hardening": check_console_qa_hardening(),
    }
    all_ok = all(len(v) == 0 for v in results.values())
    out = {"ok": all_ok, "checks": {k: {"passed": len(v) == 0, "failures": v} for k, v in results.items()}}
    if args.json:
        print(json.dumps(out, indent=2))
    else:
        for name, detail in out["checks"].items():
            status = "PASS" if detail["passed"] else "FAIL"
            print(f"{status}  check={name}")
            for f in detail["failures"]:
                print("      " + str(f))
    sys.exit(0 if all_ok else 1)

if __name__ == "__main__":
    main()
