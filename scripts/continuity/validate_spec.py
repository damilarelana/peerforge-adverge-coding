#!/usr/bin/env python3
"""
scripts/continuity/validate_spec.py — The Continuity Validator.

Eighteen checks (sixteen fail-closed, two advisory). Produces errors, not advice.
Exit 0 on success; exit 1 on any hard-check failure with a specific message.
Called by the git pre-commit hook, by postflight.py, and by `make verify`.

Usage:
    validate_spec.py            human-readable output
    validate_spec.py --json     machine-readable result on stdout (CS-45)

Design notes
------------
* Check 1 (drift) compares a SHA-256 digest of the specification bytes against
  FOUNDATIONS/spec_digest.txt. mtime is deliberately not used: `git checkout`
  does not preserve mtimes, so an mtime check both false-positives after a
  clean checkout and false-negatives when a spec edit is made within the same
  filesystem timestamp tick.
* Checks 13-15 and 18 are advisory (Part A4): they emit WARN and never fail the run.
* Every check returns (status, detail) where status is "pass" / "warn" / "fail".
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
REPO = _HERE.parents[2]  # application root (development/code)
CHECKOUT = next((parent for parent in _HERE.parents
                 if (parent / "design").is_dir() and (parent / "development").is_dir()),
                REPO)
SPEC = CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"
FOUND = REPO / "FOUNDATIONS"
SNAPSHOTS = REPO / "snapshots"
DIAGRAMS = FOUND / "diagrams"
DIGEST = FOUND / "spec_digest.txt"
BANNED = (
    "[BANNED-AGENT-REMOVED-01 — E-PURGE-582 / GUC-BANNED-01]",
    "[BANNED-AGENT-REMOVED-02 — E-PURGE-582 / GUC-BANNED-01]",
    "[BANNED-AGENT-REMOVED-03 — E-PURGE-582 / GUC-BANNED-01]",
    "[BANNED-AGENT-REMOVED-04 — E-PURGE-582 / GUC-BANNED-01]",
)
SIX_STYLES = (".mmd", ".txt", ".archify.json", ".editorial.html",
              ".graphify.json", ".lieflat.html")
ALLOWED_PURGE_CONTEXTS = (
    "AGENT-PURGE", "E-PURGE-582", "Invariant", "Part 77",
    "FORBIDDEN_AGENTS", "purge_list.yaml", "purge note", "purged",
)

_RESULTS = []  # list[dict] populated by _record()


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _record(check: int, name: str, status: str, detail: str = "") -> int:
    """Record a check result. Returns 0 for pass/warn, 1 for fail."""
    _RESULTS.append({"check": check, "name": name, "status": status,
                     "detail": detail})
    if status == "fail":
        print(f"ERROR [check {check} {name}]: {detail}", file=sys.stderr)
    elif status == "warn":
        print(f"WARN  [check {check} {name}]: {detail}", file=sys.stderr)
    return 1 if status == "fail" else 0


def _err(check: int, msg: str) -> None:
    # compatibility shim used by the check bodies copied from Part A4
    _record(check, "raw", "fail", msg)


def _yaml(path: Path):
    import yaml
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _jsonl(path: Path):
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def _all_feature_files():
    return sorted((FOUND / "features").glob("*.yaml"))


def _all_component_files():
    return sorted((FOUND / "components").glob("*.yaml"))


def _spec_text() -> str:
    return SPEC.read_text(encoding="utf-8") if SPEC.exists() else ""


def _spec_digest() -> str:
    return hashlib.sha256(SPEC.read_bytes()).hexdigest()


# --------------------------------------------------------------------------
# Check 1: drift (content digest, not mtime)
# --------------------------------------------------------------------------
def check_1_drift() -> int:
    if not SPEC.exists():
        return _record(1, "drift", "fail", f"spec missing at {SPEC}")
    files = _all_feature_files() + _all_component_files()
    if not files:
        return _record(1, "drift", "fail",
                       "FOUNDATIONS has no feature or component files")
    if not DIGEST.exists():
        return _record(1, "drift", "fail",
                       "FOUNDATIONS/spec_digest.txt missing; run "
                       "scripts/continuity/_recompute_hash.py")
    recorded = DIGEST.read_text(encoding="utf-8").strip()
    actual = _spec_digest()
    if actual != recorded:
        return _record(1, "drift", "fail",
                       "spec changed since FOUNDATIONS was last regenerated "
                       f"(recorded={recorded[:12]} actual={actual[:12]}); "
                       "run scripts/continuity/_recompute_hash.py after "
                       "reviewing FOUNDATIONS")
    return _record(1, "drift", "pass")


# --------------------------------------------------------------------------
# Check 2: traceability
# --------------------------------------------------------------------------
def check_2_traceability() -> int:
    feat_ids, comp_ids = set(), set()
    for p in _all_feature_files():
        f = _yaml(p)
        fid = f.get("id")
        if not fid:
            return _record(2, "traceability", "fail",
                           f"feature file {p.name} missing id")
        if fid in feat_ids:
            return _record(2, "traceability", "fail", f"duplicate feature id {fid}")
        feat_ids.add(fid)
    for p in _all_component_files():
        c = _yaml(p)
        cid = c.get("id")
        if not cid:
            return _record(2, "traceability", "fail",
                           f"component file {p.name} missing id")
        if cid in comp_ids:
            return _record(2, "traceability", "fail",
                           f"duplicate component id {cid}")
        comp_ids.add(cid)
    for p in _all_feature_files():
        f = _yaml(p)
        used = set(f.get("enabled_components", []))
        if not used:
            return _record(2, "traceability", "fail",
                           f"feature {f['id']} has no enabled_components")
        missing = used - comp_ids
        if missing:
            return _record(2, "traceability", "fail",
                           f"feature {f['id']} references unknown components: "
                           f"{sorted(missing)}")
    for p in _all_component_files():
        c = _yaml(p)
        enables = set(c.get("enables_features", []))
        if not enables:
            return _record(2, "traceability", "fail",
                           f"component {c['id']} enables no features")
        missing = enables - feat_ids
        if missing:
            return _record(2, "traceability", "fail",
                           f"component {c['id']} references unknown features: "
                           f"{sorted(missing)}")
    return _record(2, "traceability", "pass",
                   f"{len(feat_ids)} features, {len(comp_ids)} components")


# --------------------------------------------------------------------------
# Check 3: removal requires an ADR
# --------------------------------------------------------------------------
def check_3_removal_adr() -> int:
    ledger_path = FOUND / "removal_ledger.jsonl"
    if not ledger_path.exists():
        return _record(3, "removal_adr", "fail",
                       "FOUNDATIONS/removal_ledger.jsonl missing")
    ledger = _jsonl(ledger_path)
    adr_dir = FOUND / "adr"
    for entry in ledger:
        slug = entry.get("entry_id", "")
        if not slug:
            return _record(3, "removal_adr", "fail",
                           "removal_ledger entry without entry_id")
        found = bool(list(adr_dir.glob(f"ADR-*-{slug}*.md"))) if adr_dir.exists() else False
        if not found:
            return _record(3, "removal_adr", "fail",
                           f"removal {slug} has no matching ADR in FOUNDATIONS/adr/")
    return _record(3, "removal_adr", "pass",
                   f"{len(ledger)} removal(s), all with ADRs")


# --------------------------------------------------------------------------
# Check 4: do_not_remove integrity
# --------------------------------------------------------------------------
def check_4_do_not_remove() -> int:
    ledger = _jsonl(FOUND / "removal_ledger.jsonl")
    justs = _jsonl(FOUND / "justifications.jsonl")
    dnr = {j["feature_or_component_id"]: j for j in justs
           if j.get("do_not_remove") and j.get("feature_or_component_id")}
    superseded = {j.get("supersedes"): j for j in justs if j.get("supersedes")}
    for entry in ledger:
        item = entry.get("removed_item_id")
        if item in dnr:
            superseding = entry.get("justification_supersedes")
            if not superseding or superseding not in superseded:
                return _record(
                    4, "do_not_remove", "fail",
                    f"{item} is do_not_remove but removal "
                    f"{entry.get('entry_id')} has no valid superseding justification")
    return _record(4, "do_not_remove", "pass",
                   f"{len(ledger)} removal(s) checked against {len(dnr)} "
                   "do_not_remove justification(s)")


# --------------------------------------------------------------------------
# Check 5: hash match
# --------------------------------------------------------------------------
def _hash_foundations() -> str:
    """Digest exactly what _recompute_hash.py digests.

    The exclusion set must be identical in both places or the validator
    rejects every tree the generator just wrote. `work-in-progress/` is
    checkpoint scratch space (see checkpoint.py); `.lock` is a transient
    lock file. `hash.txt` cannot hash itself.
    """
    h = hashlib.sha256()
    for p in sorted(FOUND.rglob("*")):
        if not p.is_file() or p.name in ("hash.txt", ".lock"):
            continue
        rel = p.relative_to(FOUND)
        if rel.parts and rel.parts[0] == "work-in-progress":
            continue
        h.update(str(rel).encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def check_5_hash_match() -> int:
    hf = FOUND / "hash.txt"
    if not hf.exists():
        return _record(5, "hash_match", "fail", "FOUNDATIONS/hash.txt missing")
    actual = _hash_foundations()
    recorded = hf.read_text(encoding="utf-8").strip()
    if actual != recorded:
        return _record(5, "hash_match", "fail",
                       "FOUNDATIONS hash mismatch: "
                       f"recorded={recorded[:12]} actual={actual[:12]}")
    if SNAPSHOTS.exists():
        # Only release snapshots count. `.pre-restore-*` safety copies and
        # `.restore_log.jsonl` live beside them and must not be ranked as
        # "the latest snapshot".
        versions = sorted(p for p in SNAPSHOTS.iterdir()
                          if p.is_dir() and re.match(r"^v\d", p.name))
        if versions:
            latest = versions[-1] / "hash.txt"
            if latest.exists() and latest.read_text(encoding="utf-8").strip() != actual:
                return _record(5, "hash_match", "fail",
                               f"hash differs from latest snapshot "
                               f"{versions[-1].name}")
    return _record(5, "hash_match", "pass")


# --------------------------------------------------------------------------
# Check 6: six diagrams present
# --------------------------------------------------------------------------
def check_6_diagrams() -> int:
    ids = [p.stem for p in _all_feature_files()] + \
          [p.stem for p in _all_component_files()]
    for item_id in ids:
        for style in SIX_STYLES:
            candidates = list(DIAGRAMS.rglob(f"{item_id}{style}"))
            if not candidates:
                return _record(6, "six_diagrams", "fail",
                               f"{item_id} missing diagram: {style}")
            if any(c.stat().st_size == 0 for c in candidates):
                return _record(6, "six_diagrams", "fail",
                               f"{item_id} has empty diagram: {style}")
    return _record(6, "six_diagrams", "pass",
                   f"{len(ids)} items x {len(SIX_STYLES)} styles")


# --------------------------------------------------------------------------
# Check 7: STUB integrity + FREEZE fingerprint
# --------------------------------------------------------------------------
def _fingerprint_part(spec_text: str, part_ref: str) -> str:
    m = re.search(rf"^# PART {re.escape(part_ref)}(?:\b.*)?$", spec_text, re.M)
    if not m:
        return ""
    start = m.end()
    nxt = re.search(r"^# PART ", spec_text[start:], re.M)
    end = start + nxt.start() if nxt else len(spec_text)
    return hashlib.sha256(spec_text[start:end].encode()).hexdigest()


def check_7_stub_and_freeze() -> int:
    stubs_doc = _yaml(FOUND / "stubs.yaml")
    stubs = stubs_doc.get("stubs", []) if isinstance(stubs_doc, dict) else []
    spec_text = _spec_text()
    for s in stubs:
        marker = s.get("spec_marker", "")
        if not marker:
            return _record(7, "stub_and_freeze", "fail",
                           f"stub {s.get('id')} has no spec_marker")
        if marker not in spec_text:
            return _record(7, "stub_and_freeze", "fail",
                           f"stub {s['id']} spec marker {marker!r} not found in spec")
    freeze = _yaml(FOUND / "freeze_list.yaml")
    for part_ref, fingerprint in (freeze.get("fingerprints") or {}).items():
        actual = _fingerprint_part(spec_text, str(part_ref))
        if actual != fingerprint:
            return _record(7, "stub_and_freeze", "fail",
                           f"frozen section {part_ref} mutated")
    return _record(7, "stub_and_freeze", "pass",
                   f"{len(stubs)} stub marker(s), "
                   f"{len(freeze.get('fingerprints') or {})} frozen fingerprint(s)")


# --------------------------------------------------------------------------
# Check 8: E-PURGE
# --------------------------------------------------------------------------
def check_8_e_purge() -> int:
    for p in FOUND.rglob("*"):
        if not p.is_file() or p.suffix in (".pyc",):
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        for token in BANNED:
            idx = text.find(token)
            while idx != -1:
                window = text[max(0, idx - 250):idx + 250].lower()
                if not any(c.lower() in window for c in ALLOWED_PURGE_CONTEXTS):
                    return _record(
                        8, "e_purge", "fail",
                        f"banned token {token!r} in "
                        f"{p.relative_to(REPO)} outside allowed context")
                idx = text.find(token, idx + 1)
    return _record(8, "e_purge", "pass")


# --------------------------------------------------------------------------
# Check 9: renumbering
# --------------------------------------------------------------------------
def check_9_renumbering() -> int:
    ledger = _jsonl(FOUND / "renumbering_ledger.jsonl")
    inv = _yaml(FOUND / "invariants.yaml").get("invariants", [])
    current = {e["id"] for e in inv if isinstance(e, dict) and "id" in e}
    old_ids = {e["old_id"] for e in ledger}
    new_ids = {e["new_id"] for e in ledger}
    reused = current & old_ids - new_ids
    if reused:
        return _record(9, "renumbering", "fail",
                       f"invariant IDs reused that were previously renumbered: "
                       f"{sorted(reused)}")
    for e in ledger:
        if e["new_id"] not in current:
            return _record(9, "renumbering", "fail",
                           f"renumbering ledger maps to {e['new_id']} which is "
                           "not in current invariants.yaml")
        if "part_77_cite" not in e:
            return _record(9, "renumbering", "fail",
                           f"renumbering ledger entry {e['old_id']}→{e['new_id']} "
                           "missing part_77_cite")
    return _record(9, "renumbering", "pass",
                   f"{len(ledger)} renumbering entries")


# --------------------------------------------------------------------------
# Check 10: compaction exclusion
# --------------------------------------------------------------------------
def check_10_compaction_exclusion() -> int:
    excl = FOUND / "compaction_exclusions.txt"
    if not excl.exists():
        return _record(10, "compaction_exclusion", "fail",
                       "FOUNDATIONS/compaction_exclusions.txt missing")
    text = excl.read_text(encoding="utf-8")
    for required in ("FOUNDATIONS/", "AGENTS.md", "CONSTITUTION.md"):
        if required not in text:
            return _record(10, "compaction_exclusion", "fail",
                           f"compaction exclusion list missing {required}")
    return _record(10, "compaction_exclusion", "pass")


# --------------------------------------------------------------------------
# Check 11: schema conformance (Part A4)
# --------------------------------------------------------------------------
def check_11_schema() -> int:
    schema_path = FOUND / "schema.yaml"
    if not schema_path.exists():
        return _record(11, "schema_conformance", "fail",
                       "FOUNDATIONS/schema.yaml missing")
    schema = _yaml(schema_path)
    specs = {
        "feature": (schema.get("feature") or {}, _all_feature_files()),
        "component": (schema.get("component") or {}, _all_component_files()),
    }
    for kind, (rule, files) in specs.items():
        required = rule.get("required", [])
        for p in files:
            doc = _yaml(p)
            missing = [k for k in required if k not in doc]
            if missing:
                return _record(11, "schema_conformance", "fail",
                               f"{kind} {p.name} missing required key(s): {missing}")
    inv_rule = schema.get("invariant") or {}
    if inv_rule.get("required"):
        for entry in _yaml(FOUND / "invariants.yaml").get("invariants", []):
            missing = [k for k in inv_rule["required"] if k not in entry]
            if missing:
                return _record(11, "schema_conformance", "fail",
                               f"invariant {entry.get('id', '?')} missing "
                               f"required key(s): {missing}")
    stub_rule = schema.get("stub") or {}
    if stub_rule.get("required"):
        for entry in _yaml(FOUND / "stubs.yaml").get("stubs", []):
            missing = [k for k in stub_rule["required"] if k not in entry]
            if missing:
                return _record(11, "schema_conformance", "fail",
                               f"stub {entry.get('id', '?')} missing "
                               f"required key(s): {missing}")
    return _record(11, "schema_conformance", "pass")


# --------------------------------------------------------------------------
# Check 12: pre-restore safety (vacuous pass if no restore happened)
# --------------------------------------------------------------------------
def check_12_pre_restore() -> int:
    logs = [FOUND / "restore_log.jsonl", SNAPSHOTS / ".restore_log.jsonl"]
    total = 0
    for log in logs:
        if not log.exists():
            continue
        base = log.parent
        for entry in _jsonl(log):
            total += 1
            marker = entry.get("pre_restore_dir")
            if not marker:
                return _record(12, "pre_restore_safety", "fail",
                               f"{log.name}: restore entry without pre_restore_dir")
            if not (base / marker).is_dir():
                return _record(12, "pre_restore_safety", "fail",
                               f"{log.name}: restore entry references missing "
                               f"safety snapshot {marker}")
    if total == 0:
        return _record(12, "pre_restore_safety", "pass",
                       "no restore log; vacuous pass")
    return _record(12, "pre_restore_safety", "pass",
                   f"{total} restore(s) with safety snapshots")


# --------------------------------------------------------------------------
# Check 13: in-code annotation (soft)
# --------------------------------------------------------------------------
def check_13_in_code() -> int:
    missing = []
    for p in _all_component_files():
        c = _yaml(p)
        ann = c.get("in_code_annotation")
        if not ann:
            continue
        hits = list((REPO / "adverge").rglob("*.py")) if (REPO / "adverge").exists() else []
        if not any(ann in h.read_text(encoding="utf-8", errors="ignore") for h in hits):
            missing.append(f"{c['id']} -> {ann!r}")
    if missing:
        return _record(13, "in_code_annotation", "warn",
                       "component annotation(s) absent from adverge/: "
                       + "; ".join(missing))
    return _record(13, "in_code_annotation", "pass")


# --------------------------------------------------------------------------
# Check 14: link confidence (soft)
# --------------------------------------------------------------------------
def check_14_confidence() -> int:
    trace = FOUND / "traceability.json"
    if not trace.exists():
        return _record(14, "link_confidence", "warn",
                       "FOUNDATIONS/traceability.json missing")
    data = json.loads(trace.read_text(encoding="utf-8"))
    low = []

    def walk(obj, path=""):
        if isinstance(obj, dict):
            if "confidence" in obj and isinstance(obj["confidence"], (int, float)) \
                    and obj["confidence"] < 0.5:
                low.append(f"{path or '<root>'}={obj['confidence']}")
            for k, v in obj.items():
                walk(v, f"{path}.{k}" if path else str(k))
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                walk(v, f"{path}[{i}]")

    walk(data)
    if low:
        return _record(14, "link_confidence", "warn",
                       f"{len(low)} low-confidence link(s): {low[:5]}")
    return _record(14, "link_confidence", "pass")


# --------------------------------------------------------------------------
# Check 15: branch-name convention (soft)
# --------------------------------------------------------------------------
def check_15_branch_name() -> int:
    justs = _jsonl(FOUND / "justifications.jsonl")
    if not any(j.get("do_not_remove") for j in justs):
        return _record(15, "branch_name", "pass",
                       "no do_not_remove justifications; vacuous pass")
    try:
        branch = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=str(REPO), capture_output=True, text=True, check=False,
        ).stdout.strip()
    except OSError as e:  # git not installed
        return _record(15, "branch_name", "warn", f"cannot read branch: {e}")
    if not branch.startswith("continuity/"):
        return _record(15, "branch_name", "warn",
                       f"changes touch do_not_remove entries but branch is "
                       f"{branch!r}, expected 'continuity/<change_id>'")
    return _record(15, "branch_name", "pass")


# --------------------------------------------------------------------------
# Check 16: MCP hygiene (hard) — Part 213
# --------------------------------------------------------------------------
def check_16_mcp_hygiene() -> int:
    server = FOUND / "mcp_server.py"
    if not server.exists():
        return _record(16, "mcp_hygiene", "pass",
                       "MCP server absent; optional")

    text = server.read_text(encoding="utf-8")

    h1_forbidden = (
        "import subprocess", "from subprocess",
        "os.system(", "os.popen(",
        "eval(", "exec(", "compile(",
    )
    for token in h1_forbidden:
        if token in text:
            return _record(16, "mcp_hygiene", "fail",
                           f"MCP server contains forbidden primitive: {token!r} (H1)")

    h2_forbidden = (
        '"transport": "http"', "'transport': 'http'",
        '"transport": "sse"', "'transport': 'sse'",
        '"transport": "websocket"', "'transport': 'websocket'",
        '"transport": "tcp"', "'transport': 'tcp'",
    )
    for token in h2_forbidden:
        if token in text:
            return _record(16, "mcp_hygiene", "fail",
                           f"MCP server declares forbidden transport: {token!r} (H2)")

    h3_forbidden = (
        "import socket", "from socket",
        "import http.server", "from http.server",
        "import uvicorn", "from uvicorn",
        "import fastapi", "from fastapi",
        "import aiohttp", "from aiohttp",
        "import requests", "from requests",
        "import urllib", "from urllib",
        "import httpx", "from httpx",
    )
    for token in h3_forbidden:
        if token in text:
            return _record(16, "mcp_hygiene", "fail",
                           f"MCP server imports network primitive: {token!r} (H3)")

    h4_forbidden = tuple(
        f'open(FOUND / "{name}", {mode})'
        for name in (
            "features.yaml", "components.yaml", "invariants.yaml", "stubs.yaml",
            "removal_ledger.jsonl", "justifications.jsonl",
            "renumbering_ledger.jsonl", "impact_graph.json",
        )
        for mode in ('"a"', '"w"')
    )
    for token in h4_forbidden:
        if token in text:
            return _record(16, "mcp_hygiene", "fail",
                           f"MCP server writes to a validated path (H4): {token!r}")

    # The MCP server config belongs to the application root. It sits beside the
    # FOUNDATIONS tree it launches, so a relative `args[0]` resolves from the
    # config's own directory and no checkout-root copy is needed.
    mcp_json = REPO / ".mcp.json"
    if not mcp_json.exists():
        mcp_json = CHECKOUT / ".mcp.json"
    if mcp_json.exists():
        try:
            data = json.loads(mcp_json.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            return _record(16, "mcp_hygiene", "fail",
                           f".mcp.json is not valid JSON: {e}")
        servers = data.get("mcpServers", {})
        if set(servers.keys()) != {"foundations"}:
            return _record(16, "mcp_hygiene", "fail",
                           ".mcp.json must declare exactly one server "
                           f"'foundations'; got {sorted(servers.keys())}")
        entry = servers["foundations"]
        if entry.get("command") != "python3":
            return _record(16, "mcp_hygiene", "fail",
                           ".mcp.json foundations.command must be 'python3'; "
                           f"got {entry.get('command')!r}")
        if entry.get("args") != ["FOUNDATIONS/mcp_server.py"]:
            return _record(16, "mcp_hygiene", "fail",
                           ".mcp.json foundations.args must be "
                           f"['FOUNDATIONS/mcp_server.py']; got {entry.get('args')!r}")
        if entry.get("transport", "stdio") != "stdio":
            return _record(16, "mcp_hygiene", "fail",
                           ".mcp.json foundations.transport must be 'stdio'; "
                           f"got {entry.get('transport')!r}")
    return _record(16, "mcp_hygiene", "pass")


# --------------------------------------------------------------------------
# Check 17: one definition row per invariant id (hard)
# --------------------------------------------------------------------------
def check_17_invariant_unique() -> int:
    """An INV id names exactly one obligation, so it has exactly one row.

    A duplicated row is either a copy-paste artefact or a silent redefinition;
    both make a "count the rows" build check disagree with the number of
    obligations. This gate exists because the specification itself carried a
    byte-identical duplicate of the INV-4438..4457 table and no gate noticed.
    """
    text = _spec_text()
    rows = re.findall(r"^\| (INV-\d+) \|", text, re.M)
    dupes = sorted({i for i in rows if rows.count(i) > 1})
    if dupes:
        return _record(17, "invariant_unique", "fail",
                       "invariant id defined more than once: "
                       + ", ".join(dupes[:12])
                       + (" ..." if len(dupes) > 12 else ""))
    return _record(17, "invariant_unique", "pass",
                   f"{len(rows)} definition rows, every id unique")


# --------------------------------------------------------------------------
# Check 18: identical PART headings outside quotes (advisory)
# --------------------------------------------------------------------------
def _iter_outside_fences_and_quotes(text: str):
    """Yield (lineno, line) for lines that are neither fenced code nor quoted.

    "Quoted" means inside a ``--- BEGIN VERBATIM ... END VERBATIM ---`` block,
    which reproduces a source plan that carries its own PART heading. The fence
    walker follows CommonMark: a closing fence is at least as long as its
    opener and carries nothing but backticks. It is deliberately conservative —
    if the document ever ends inside an open fence the remaining headings are
    simply not examined, which can hide a duplicate but can never invent one.
    """
    fence_len = None
    verbatim = False
    for lineno, line in enumerate(text.splitlines(), start=1):
        match = re.match(r"^(`{3,})(.*)$", line.rstrip())
        if match:
            if fence_len is None:
                fence_len = len(match.group(1))
            elif len(match.group(1)) >= fence_len and not match.group(2).strip():
                fence_len = None
            continue
        # Anchored to line start: a paragraph that QUOTES the convention — the
        # spec describes its own markers at least once — must not open a region
        # that then hides every heading after it.
        if re.match(r"^\s*---\s*BEGIN VERBATIM", line):
            verbatim = True
            continue
        if re.match(r"^\s*---\s*END VERBATIM", line):
            verbatim = False
            continue
        if fence_len is None and not verbatim:
            yield lineno, line


def check_18_part_heading_unique() -> int:
    text = _spec_text()
    seen = {}
    for lineno, line in _iter_outside_fences_and_quotes(text):
        match = re.match(r"^# (PART .*)$", line)
        if not match:
            continue
        title = re.sub(r"\s+", " ", match.group(1)).strip()
        seen.setdefault(title, []).append(lineno)
    repeated = {t: lines for t, lines in seen.items() if len(lines) > 1}
    if repeated:
        title, lines = sorted(repeated.items(), key=lambda kv: kv[1][0])[0]
        return _record(18, "part_heading_unique", "warn",
                       f"{len(repeated)} PART heading(s) repeated verbatim outside "
                       f"quotes; first {title[:70]!r} at lines {lines[:4]}")
    return _record(18, "part_heading_unique", "pass",
                   f"{len(seen)} PART headings, all unique outside quotes")


CHECKS = [
    ("drift", check_1_drift),
    ("traceability", check_2_traceability),
    ("removal_adr", check_3_removal_adr),
    ("do_not_remove", check_4_do_not_remove),
    ("hash_match", check_5_hash_match),
    ("six_diagrams", check_6_diagrams),
    ("stub_and_freeze", check_7_stub_and_freeze),
    ("e_purge", check_8_e_purge),
    ("renumbering", check_9_renumbering),
    ("compaction_exclusion", check_10_compaction_exclusion),
    ("schema_conformance", check_11_schema),
    ("pre_restore_safety", check_12_pre_restore),
    ("in_code_annotation", check_13_in_code),
    ("link_confidence", check_14_confidence),
    ("branch_name", check_15_branch_name),
    ("mcp_hygiene", check_16_mcp_hygiene),
    ("invariant_unique", check_17_invariant_unique),
    ("part_heading_unique", check_18_part_heading_unique),
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Continuity validator (18 checks)")
    ap.add_argument("--json", action="store_true",
                    help="emit a machine-readable result on stdout")
    ap.add_argument("--spec", default=None,
                    help="specification path (default: the live v9.10 file)")
    args = ap.parse_args(argv)
    global SPEC
    if args.spec:
        SPEC = Path(args.spec).resolve()

    del _RESULTS[:]
    failures = 0
    warnings = 0
    for name, fn in CHECKS:
        before = len(_RESULTS)
        rc = fn()
        if len(_RESULTS) == before:
            # a check body copied from Part A4 called _err() directly
            _RESULTS.append({"check": -1, "name": name,
                             "status": "fail" if rc else "pass", "detail": ""})
        failures += 1 if rc else 0
        warnings += sum(1 for r in _RESULTS[before:] if r["status"] == "warn")
        if len(_RESULTS) > before and _RESULTS[-1]["status"] == "warn":
            pass

    if args.json:
        print(json.dumps({
            "ok": failures == 0,
            "spec": str(SPEC.relative_to(CHECKOUT)),
            "hard_failures": failures,
            "warnings": warnings,
            "checks": _RESULTS,
        }, indent=2))
    else:
        for r in _RESULTS:
            label = {"pass": "PASS", "warn": "WARN", "fail": "FAIL"}[r["status"]]
            print(f"[{label}] {r['name']}"
                  + (f" — {r['detail']}" if r["detail"] else ""))
        if failures:
            print(f"\n{failures} of {len(CHECKS)} checks failed. Commit refused.",
                  file=sys.stderr)
        else:
            print(f"\nAll {len(CHECKS)} checks passed "
                  f"({warnings} warning(s)).")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
