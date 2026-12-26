"""Blind handoff pilot: seal inputs, freeze a PRD, audit the reconciliation.

This is deliberately not a generator. It does not call a model and it never
reads the implementation. The writer (human or agent) works only from the
sealed inputs; this module enforces that the bundle contains no source files,
that the PRD is frozen before reconciliation, and that the PRD carries the
evidence and sections a later auditor can check.

Pilot scope: CLI-only. No run flag, task-plan step, UI or automatic PRD exists
yet. The design context is `design/prd/HANDOFF_ASSURANCE_PLAN.md`.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

SCHEMA_VERSION = 1
CONSUMERS = ("none", "current-user", "next-agent", "maintainer", "release")
HANDOFF_CONSUMERS = frozenset({"next-agent", "maintainer", "release"})
PHASES = ("pre-code", "post-code")
TIERS = ("strong", "partial", "none")

#: Inputs are prose, data or images. A source file is never a valid handoff
#: input: the blind writer must not be able to read the implementation.
CODE_SUFFIXES = frozenset({
    ".py", ".pyi", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs",
    ".go", ".rs", ".java", ".kt", ".c", ".h", ".cc", ".cpp", ".hpp",
    ".cs", ".rb", ".php", ".swift", ".scala", ".sh", ".bash", ".zsh",
})
CODE_PARTS = frozenset({
    "adverge", "gui", "client", "server", "tests", "native-gui", "scripts",
})

REQUIRED_HEADINGS = ("objective", "non-goals", "contracts", "acceptance", "verification")
EVIDENCE_TAG = re.compile(r"\[(prompt|test|observed|spec)\]", re.IGNORECASE)
UNRESOLVED_TAG = re.compile(r"\[(inferred|assumption)\]", re.IGNORECASE)
CODE_PATH = re.compile(
    r"(?<![\w/])(?:adverge|gui|server|client|tests|native-gui)/"
    r"[\w./-]+\.(?:py|pyi|js|jsx|ts|tsx|mjs|cjs|go|rs|java|kt|c|h|cc|cpp|hpp)\b",
    re.IGNORECASE,
)
GIVEN = re.compile(r"\bGiven\b", re.IGNORECASE)
THEN = re.compile(r"\bThen\b", re.IGNORECASE)


class HandoffError(ValueError):
    """A request that cannot produce an honest handoff bundle."""


def decide_tier(consumer: Any, phase: Any, *, intent_complete: bool = False,
                independent_evidence: bool = False) -> str:
    """Return ``strong``, ``partial`` or ``none`` from the settled gate.

    A consumer is necessary but not sufficient: a strong tier needs a pre-code
    window and complete intent; a partial tier needs independent evidence. No
    other combination creates a document.
    """
    consumer_text = str(consumer or "").strip().lower()
    phase_text = str(phase or "").strip().lower()
    if consumer_text not in HANDOFF_CONSUMERS:
        return "none"
    if phase_text == "pre-code" and intent_complete:
        return "strong"
    if phase_text == "post-code" and independent_evidence:
        return "partial"
    return "none"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _unique(values: Iterable[Any]) -> List[str]:
    seen: List[str] = []
    for value in values:
        text = str(value or "").strip()
        if text and text not in seen:
            seen.append(text)
    return seen


def _event(handoff_dir: Path, event: str, message: str, detail: str = "") -> None:
    """Append one plain handoff event; UI and terminal readers show the trail."""
    row = {"at": time.time(), "event": event, "message": message,
           "detail": detail, "stage": "handoff"}
    with (handoff_dir / "events.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, sort_keys=True) + "\n")


def _record_plan(task_dir: Path, status: str, detail: str,
                 evidence: Sequence[str] = ()) -> None:
    """Add/update the optional handoff step beside the run's task plan.

    The plan is evidence, not a gate: a task without a plan, or a plan write
    that cannot happen, must never break the pilot. The step is added only when
    a bundle exists; a run with no handoff request gets no synthetic row.
    """
    try:
        from adverge import task_plan
        plan = task_plan.load(task_dir)
        if not plan:
            return
        steps = plan.setdefault("steps", [])
        step = next((row for row in steps if row.get("id") == "handoff"), None)
        if step is None:
            step = {
                "id": "handoff", "label": "Prepare handoff contract",
                "kind": "final", "status": status, "depends_on": ["deliver"],
                "skills": [], "tools": [], "services": [], "evidence": [],
            }
            steps.append(step)
        step["status"] = status
        step["detail"] = detail[:300]
        step["evidence"] = _unique(list(step.get("evidence") or []) + list(evidence))
        task_plan.write(plan, task_dir)
    except Exception:  # noqa: BLE001 - evidence must never fail the pilot
        return


def _normalise_consumer(consumer: Any) -> str:
    text = str(consumer or "").strip().lower()
    if text not in CONSUMERS:
        raise HandoffError("consumer must be one of: " + ", ".join(CONSUMERS))
    return text


def _normalise_phase(phase: Any) -> str:
    text = str(phase or "").strip().lower()
    if text not in PHASES:
        raise HandoffError("phase must be pre-code or post-code")
    return text


def _check_input(path: Path) -> Path:
    if not path.is_file():
        raise HandoffError("input is not a file: %s" % path)
    resolved = path.resolve()
    lowered = {part.lower() for part in resolved.parts}
    if lowered & CODE_PARTS:
        raise HandoffError("source-tree input is not allowed: %s" % path)
    if resolved.suffix.lower() in CODE_SUFFIXES:
        raise HandoffError("code file is not allowed as handoff input: %s" % path)
    return resolved


def _copy_input(src: Path, role: str, index: int, dest: Path) -> Dict[str, Any]:
    suffix = src.suffix.lower() or ".txt"
    name = "%s-%d%s" % (role, index, suffix) if index > 1 else "%s%s" % (role, suffix)
    target = dest / name
    data = src.read_bytes()
    target.write_bytes(data)
    return {
        "role": role,
        "name": name,
        "original_name": src.name,
        "bytes": len(data),
        "sha256": _sha256(data),
    }


def _check_test_names(names: Iterable[Any]) -> List[str]:
    clean: List[str] = []
    for raw in names:
        name = str(raw or "").strip()
        if not name:
            continue
        if "/" in name or "\\" in name or name.endswith(tuple(CODE_SUFFIXES)):
            raise HandoffError("test names must be names, not source paths: %s" % name)
        if name not in clean:
            clean.append(name)
    return clean


def prompt_text(tier: str) -> str:
    """The blind-writer instructions. It deliberately names no source file."""
    return """# Blind handoff PRD writer

You are writing an **intended-contract PRD** for a handoff. You may read only
the sealed inputs under `handoff/inputs/` and `handoff/inputs.json`. Do not open,
search, or infer from the implementation. Do not ask an implementer to explain
the code. If an input is missing, record the gap; do not invent it.

Tier: **%s**.

Write `handoff/HANDOFF_PRD.md` with these sections:

- `## Objective` — what the output is for, and for whom.
- `## Non-goals` — what it must not become.
- `## Contracts` — public interfaces, inputs/outputs, state and errors.
- `## Acceptance` — at least one **Given / When / Then** scenario.
- `## Verification` — the exact commands that prove each scenario.
- `## Known limits` — anything the evidence cannot establish.

Rules:

1. Tag every claim with `[prompt]`, `[test]`, `[observed]` or `[spec]`.
2. Do not use `[inferred]` or `[assumption]` in the PRD; resolve them first.
3. Do not name source files, internal modules or implementation details.
4. A test name is allowed; a test file path is not.
5. If the input is insufficient for a contract, say so under `Known limits`
   instead of inventing the behaviour.
6. Do not generate a specification. An existing spec is an input and remains
   authoritative.

After writing, freeze the PRD:

    python3 scripts/handoff.py seal --task-dir <task-dir>

Then reconcile it against the implementation and tests, and record the result
in `handoff/RECONCILIATION.md`. The PRD is an audit oracle, not proof.
""" % tier


def init_bundle(task_dir: Path | str, *, consumer: Any, phase: Any,
                prompt: Path | str, acceptance: Optional[Path | str] = None,
                interface: Sequence[Path | str] = (),
                qa: Sequence[Path | str] = (),
                spec: Sequence[Path | str] = (),
                test_names: Sequence[str] = (),
                intent_complete: bool = False,
                independent_evidence: bool = False) -> Dict[str, Any]:
    """Create a sealed handoff bundle; refuse a no-document tier.

    The tier is computed, not accepted from the caller. A bundle is written
    only for a real handoff consumer with enough independent evidence.
    """
    consumer_text = _normalise_consumer(consumer)
    phase_text = _normalise_phase(phase)
    tier = decide_tier(consumer_text, phase_text, intent_complete=intent_complete,
                       independent_evidence=independent_evidence)
    if tier == "none":
        raise HandoffError(
            "no PRD tier: a next-agent/maintainer/release consumer and a "
            "pre-code complete intent or post-code independent evidence are required"
        )
    root = Path(task_dir).expanduser()
    if not root.is_dir():
        raise HandoffError("task dir does not exist: %s" % root)
    handoff_dir = root / "handoff"
    inputs_dir = handoff_dir / "inputs"
    if handoff_dir.exists():
        raise HandoffError("handoff bundle already exists: %s" % handoff_dir)
    if tier == "strong" and not acceptance:
        raise HandoffError("a strong tier requires an acceptance contract")
    source_path = _check_input(Path(prompt))
    if acceptance:
        acceptance_path = _check_input(Path(acceptance))
    else:
        acceptance_path = None
    interfaces = [_check_input(Path(item)) for item in interface]
    qas = [_check_input(Path(item)) for item in qa]
    specs = [_check_input(Path(item)) for item in spec]
    names = _check_test_names(test_names)
    if tier == "partial" and not (interfaces or qas or specs or names):
        raise HandoffError(
            "a partial tier requires independent evidence: interface, QA, spec or test names"
        )

    inputs_dir.mkdir(parents=True)
    sources: List[Dict[str, Any]] = []
    sources.append(_copy_input(source_path, "prompt", 1, inputs_dir))
    if acceptance_path:
        sources.append(_copy_input(acceptance_path, "acceptance", 1, inputs_dir))
    for role, paths in (("interface", interfaces), ("qa", qas), ("spec", specs)):
        for index, path in enumerate(paths, 1):
            sources.append(_copy_input(path, role, index, inputs_dir))

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "consumer": consumer_text,
        "phase": phase_text,
        "tier": tier,
        "code_excluded": True,
        "created_at": time.time(),
        "test_names": names,
        "sources": sources,
    }
    (handoff_dir / "inputs.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (handoff_dir / "BLIND_PRD_PROMPT.md").write_text(
        prompt_text(tier), encoding="utf-8")
    _event(handoff_dir, "handoff.decision", "handoff requested",
           "tier=%s consumer=%s phase=%s" % (tier, consumer_text, phase_text))
    _event(handoff_dir, "handoff.sealed", "handoff inputs sealed",
           "%d sources; code_excluded=true" % len(sources))
    _record_plan(handoff_dir.parent, "pending",
                 "tier=%s · consumer=%s · PRD pending" % (tier, consumer_text),
                 ("handoff/inputs.json", "handoff/BLIND_PRD_PROMPT.md"))
    return manifest


def seal_bundle(task_dir: Path | str,
                prd: Optional[Path | str] = None) -> Dict[str, Any]:
    """Freeze the PRD hash and record the manifest hash it was written against."""
    root = Path(task_dir).expanduser()
    handoff_dir = root / "handoff"
    manifest_path = handoff_dir / "inputs.json"
    if not manifest_path.is_file():
        raise HandoffError("handoff inputs are not sealed yet: %s" % manifest_path)
    manifest = json.loads(_read(manifest_path))
    if not isinstance(manifest, dict):
        raise HandoffError("handoff/inputs.json is not an object")
    prd_path = Path(prd) if prd else handoff_dir / "HANDOFF_PRD.md"
    if not prd_path.is_file():
        raise HandoffError("PRD not found: %s" % prd_path)
    try:
        relative_prd = prd_path.resolve().relative_to(handoff_dir.resolve())
    except ValueError as exc:
        raise HandoffError("the PRD must live inside the handoff directory") from exc
    data = prd_path.read_bytes()
    seal = {
        "schema_version": SCHEMA_VERSION,
        "tier": manifest.get("tier"),
        "consumer": manifest.get("consumer"),
        "prd": str(relative_prd),
        "prd_sha256": _sha256(data),
        "inputs_sha256": _sha256(manifest_path.read_bytes()),
        "sealed_at": time.time(),
    }
    (handoff_dir / "seal.json").write_text(
        json.dumps(seal, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _event(handoff_dir, "handoff.frozen", "handoff PRD frozen",
           "sha256=%s" % seal["prd_sha256"][:12])
    _record_plan(handoff_dir.parent, "pending",
                 "tier=%s · consumer=%s · PRD frozen; audit pending"
                 % (seal.get("tier"), seal.get("consumer")),
                 ("handoff/HANDOFF_PRD.md", "handoff/seal.json"))
    return seal


def _headings(text: str) -> Dict[str, bool]:
    found: Dict[str, bool] = {}
    for heading in REQUIRED_HEADINGS:
        found[heading] = bool(re.search(
            r"^#{1,6}\s*" + re.escape(heading) + r"\b", text, re.IGNORECASE | re.MULTILINE))
    return found


def audit_bundle(task_dir: Path | str) -> Dict[str, Any]:
    """Check a frozen PRD for evidence, required sections and source leakage."""
    root = Path(task_dir).expanduser()
    handoff_dir = root / "handoff"
    problems: List[str] = []
    checks: Dict[str, Any] = {}
    manifest_path = handoff_dir / "inputs.json"
    seal_path = handoff_dir / "seal.json"
    if not manifest_path.is_file():
        return {"ok": False, "checks": checks, "problems": ["missing handoff/inputs.json"]}
    if not seal_path.is_file():
        return {"ok": False, "checks": checks, "problems": ["missing handoff/seal.json"]}
    try:
        manifest = json.loads(_read(manifest_path))
        seal = json.loads(_read(seal_path))
    except (OSError, ValueError) as exc:
        return {"ok": False, "checks": checks, "problems": ["unreadable manifest/seal: %s" % exc]}
    if not isinstance(manifest, dict) or not isinstance(seal, dict):
        return {"ok": False, "checks": checks, "problems": ["manifest/seal is not an object"]}
    checks["code_excluded"] = bool(manifest.get("code_excluded"))
    if not checks["code_excluded"]:
        problems.append("manifest does not declare code_excluded")
    for row in manifest.get("sources") or []:
        name = str(row.get("name") or "")
        suffix = Path(name).suffix.lower()
        if suffix in CODE_SUFFIXES:
            problems.append("sealed source has a code suffix: %s" % name)
        if any(part.lower() in CODE_PARTS for part in Path(name).parts):
            problems.append("sealed source has a source-tree path: %s" % name)

    prd_path = handoff_dir / str(seal.get("prd") or "HANDOFF_PRD.md")
    try:
        prd_path.resolve().relative_to(handoff_dir.resolve())
    except ValueError:
        problems.append("sealed PRD path leaves the handoff directory")
        return {"ok": False, "checks": checks, "problems": problems}
    if not prd_path.is_file():
        problems.append("sealed PRD not found: %s" % prd_path)
        return {"ok": False, "checks": checks, "problems": problems}
    data = prd_path.read_bytes()
    checks["prd_frozen"] = _sha256(data) == str(seal.get("prd_sha256") or "")
    if not checks["prd_frozen"]:
        problems.append("PRD changed after sealing")
    checks["inputs_frozen"] = _sha256(manifest_path.read_bytes()) == str(seal.get("inputs_sha256") or "")
    if not checks["inputs_frozen"]:
        problems.append("handoff inputs changed after sealing")

    text = data.decode("utf-8", "replace")
    # A PRD may discuss the rule itself, e.g. "no `[inferred]` tag". Only
    # unquoted tags are annotations; inline code mentions are documentation.
    scan_text = re.sub(r"`[^`]*`", "", text)
    headings = _headings(text)
    checks["headings"] = headings
    for heading, present in headings.items():
        if not present:
            problems.append("missing section: %s" % heading)
    checks["evidence_tag"] = bool(EVIDENCE_TAG.search(scan_text))
    if not checks["evidence_tag"]:
        problems.append("PRD has no [prompt]/[test]/[observed]/[spec] evidence tag")
    checks["unresolved_tags"] = bool(UNRESOLVED_TAG.search(scan_text))
    if checks["unresolved_tags"]:
        problems.append("PRD still contains [inferred] or [assumption]")
    checks["gherkin"] = bool(GIVEN.search(text) and THEN.search(text))
    if not checks["gherkin"]:
        problems.append("PRD has no Given/Then acceptance scenario")
    checks["source_paths"] = bool(CODE_PATH.search(text))
    if checks["source_paths"]:
        problems.append("PRD names an implementation source path")
    ok = not problems
    report = {"ok": ok, "checks": checks, "problems": problems}
    (handoff_dir / "audit.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _event(handoff_dir, "handoff.audit",
           "handoff audit " + ("PASS" if ok else "FAIL"),
           "%d problems" % len(problems))
    _record_plan(handoff_dir.parent, "complete" if ok else "failed",
                 "audit=%s · %d problems" % ("pass" if ok else "fail", len(problems)),
                 ("handoff/HANDOFF_PRD.md", "handoff/seal.json"))
    return report


def summary(task_dir: Path | str) -> Dict[str, Any]:
    """A read-only handoff summary for the run result and the reader.

    It never appends events or changes the plan; the task plan and final-output
    reader call this on every open. A missing bundle is an explicit ``none``,
    not an empty promise.
    """
    root = Path(task_dir).expanduser()
    handoff_dir = root / "handoff"
    manifest_path = handoff_dir / "inputs.json"
    if not manifest_path.is_file():
        return {"state": "none", "tier": "none", "consumer": "", "events": []}
    try:
        manifest = json.loads(_read(manifest_path))
    except (OSError, ValueError):
        manifest = {}
    if not isinstance(manifest, dict):
        manifest = {}
    seal_path = handoff_dir / "seal.json"
    audit_path = handoff_dir / "audit.json"
    seal = {}
    if seal_path.is_file():
        try:
            candidate = json.loads(_read(seal_path))
            seal = candidate if isinstance(candidate, dict) else {}
        except (OSError, ValueError):
            seal = {}
    audit: Dict[str, Any] = {}
    if audit_path.is_file():
        try:
            candidate = json.loads(_read(audit_path))
            audit = candidate if isinstance(candidate, dict) else {}
        except (OSError, ValueError):
            audit = {}
    if not seal:
        state = "bundle"
    elif not audit:
        state = "frozen"
    else:
        state = "audited" if audit.get("ok") else "failed"
    prd_name = str(seal.get("prd") or "HANDOFF_PRD.md")
    prd_path = handoff_dir / prd_name
    events: List[Dict[str, Any]] = []
    events_path = handoff_dir / "events.jsonl"
    if events_path.is_file():
        for line in events_path.read_text(encoding="utf-8").splitlines()[-20:]:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                events.append(row)
    task_name = root.name
    return {
        "state": state,
        "tier": str(manifest.get("tier") or seal.get("tier") or "none"),
        "consumer": str(manifest.get("consumer") or seal.get("consumer") or ""),
        "prd": prd_name if prd_path.is_file() else "",
        "prd_url": ("/api/v3/handoff/%s/prd" % task_name) if prd_path.is_file() else "",
        "audit": audit,
        "events": events,
    }


def audit_json(report: Mapping[str, Any]) -> str:
    return json.dumps(report, indent=2, sort_keys=True)
