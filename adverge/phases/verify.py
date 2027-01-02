"""VERIFY phase — deterministic tooling as the judge (Part 3.7, VER-5).

The result dict uses the VER-5 keys exactly. A tool that cannot run fails
closed (non-zero / 0.0), except property-canary for non-Python drafts, which is
explicitly fail-open (PROP-4).

The draft reaches this module as markdown and leaves it as files. That join is
:mod:`adverge.phases.materialize` — it classifies every fence, honours the file
names a model wrote in headings or comments, and writes the tests the model
actually supplied. A model that labels both fences `python` is a normal draft,
not a failed run; a draft with no tests is reported as `tests_missing` and
fails, because the task asked for tests and the verifier will not invent them.
"""
from __future__ import annotations

import ast
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from adverge.phases.language_verify import select_language, verify_non_python
from adverge.phases.materialize import MaterializeError, materialize
from adverge.subsystems import assertion_scorer, canary_injector, coverage_validator
from adverge.subsystems.test_runner import run_pytest
from adverge.subsystems.verify_parse import (parse_mypy_output, parse_radon_json,
                                             parse_ruff_output)

VER_KEYS = ("pytest", "coverage_line", "coverage_branch", "canary_all_failed",
            "mypy_exit", "ruff_exit", "cyclomatic_complexity",
            "assertion_strength", "dead_code_lines", "proof_all_passed")


def _run(argv: List[str], cwd: Path, timeout: int = 90) -> Dict[str, Any]:
    try:
        proc = subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True,
                              timeout=timeout)
        return {"exit": proc.returncode, "out": proc.stdout, "err": proc.stderr}
    except (subprocess.TimeoutExpired, OSError) as exc:
        return {"exit": 124, "out": "", "err": str(exc)}


def _dead_code_lines(sources: List[str], tests_text: str) -> int:
    """Dead top-level functions across every written implementation module.

    A multi-module draft used to be measured through `src/main.py` alone, so a
    dead helper in `src/store.py` was invisible to the gate. The caller passes
    every module; a module that does not parse is a hard failure (999).
    """
    total = 0
    for source in sources:
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return 999
        defined = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
        used = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                used.add(node.id)
            elif isinstance(node, ast.Attribute):
                used.add(node.attr)
        dead = [name for name in defined if name not in used
                and not name.startswith("__")
                and name not in tests_text]
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name in dead:
                total += max(1, (node.end_lineno or node.lineno) - node.lineno)
    return total


def _complexity(workspace: Path) -> Dict[str, Any]:
    result = _run([sys.executable, "-m", "radon", "cc", "-j", "src"], workspace)
    if result["exit"] != 0:
        return {"average": 0.0, "max": 0.0, "available": False}
    parsed = parse_radon_json(result["out"])
    if parsed is None:
        return {"average": 0.0, "max": 0.0, "available": False}
    return {**parsed, "available": True}


def _mypy(workspace: Path, strict: bool) -> Dict[str, Any]:
    argv = [sys.executable, "-m", "mypy", "src"]
    if strict:
        argv.append("--strict")
    result = _run(argv, workspace)
    blob = result["out"] + result["err"]
    parsed = parse_mypy_output(blob)
    exit_code = 0 if result["exit"] == 0 else 1
    # `python -m mypy` exits 1 for a missing module too, so availability is read
    # from the message, not from the exit code.
    available = "No module named" not in blob
    return {"exit": exit_code, "errors": parsed.get("errors"),
            "available": available, "output": blob[-1200:]}


def _ruff(workspace: Path) -> Dict[str, Any]:
    result = _run([sys.executable, "-m", "ruff", "check", "--output-format", "json",
                   "src", "tests"], workspace)
    if result["exit"] == 0:
        return {"exit": 0, "violations": 0, "available": True,
                "output": (result["out"] + result["err"])[-800:]}
    parsed = parse_ruff_output(result["out"])
    available = "No module named" not in (result["out"] + result["err"])
    return {"exit": 1, "violations": parsed.get("violations"),
            "available": available,
            "output": (result["out"] + result["err"])[-1200:]}


def _delta_against(before: Dict[str, Any], inventory: Dict[str, Any],
                   basis: str) -> Dict[str, Any]:
    """What `inventory` removed from one baseline."""
    new_shas = {str(row.get("body_sha") or "") for row in inventory.values()}
    removed_nodes: List[str] = []
    moved_nodes: List[str] = []
    assertions_removed = 0
    for node_id, row in before.items():
        current = inventory.get(node_id)
        if current is not None:
            lost = int(row.get("count") or 0) - int(current.get("count") or 0)
            if lost > 0:
                assertions_removed += lost
                removed_nodes.append(node_id)
        elif str(row.get("body_sha") or "") in new_shas:
            moved_nodes.append(node_id)
        else:
            assertions_removed += int(row.get("count") or 0)
            removed_nodes.append(node_id)
    assertions_added = 0
    for node_id, row in inventory.items():
        prior = before.get(node_id)
        gained = int(row.get("count") or 0) - (
            int(prior.get("count") or 0) if prior else 0)
        if gained > 0:
            assertions_added += gained
    return {"basis": basis, "assertions_removed": assertions_removed,
            "assertions_added": assertions_added,
            "removed_nodes": sorted(removed_nodes),
            "moved_nodes": sorted(moved_nodes),
            "tests_removed": len([node for node in removed_nodes
                                  if node not in inventory])}


def _stage_baseline(out_dir: Path, stage: int, round_num: int,
                    inventory: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The inventory the **stage** started with, frozen on its first round.

    The previous-round baseline cannot see a removal that agent B makes of a test
    agent A added in an earlier round of the same stage: B's own previous round
    never had it. Freezing the stage-start inventory once, on the stage's first
    round, gives every later draft in that stage the same origin.
    """
    path = Path(out_dir) / ("stage_%d_start.json" % stage)
    if path.is_file():
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        snapshot = document.get("assertion_inventory")
        return snapshot if isinstance(snapshot, dict) and snapshot else None
    if round_num <= 1:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"stage": stage, "assertion_inventory": inventory},
                                   indent=2, sort_keys=True), encoding="utf-8")
        return inventory
    return None


def _assertion_delta(out_dir: Path, agent_id: str, stage: int,
                     round_num: int, inventory: Dict[str, Any]) -> Dict[str, Any]:
    """VER-5-R2: what this draft removed, against every baseline it has.

    Two baselines, and the difference between them is the point:

    * **the previous round of the same agent** — what this agent had last time;
    * **the stage-start inventory**, frozen once on round 1 — what the stage began
      with, which is the only baseline that can see agent B removing a test agent A
      added.

    A node is a **move** when its body hash reappears under another id, and a
    removal otherwise. Nothing is inferred without a baseline: `evaluated` is
    false and the fields are null, because a missing measurement is not a zero.
    """
    blank = {"evaluated": False, "reason": "", "baselines": [],
             "assertions_removed": None, "assertions_added": None,
             "tests_removed": None, "removed_nodes": [], "moved_nodes": []}
    stage_start = _stage_baseline(out_dir, stage, round_num, inventory)
    parts: List[Dict[str, Any]] = []
    if stage_start is not None and round_num > 1:
        parts.append(_delta_against(stage_start, inventory, "stage_start"))
    previous_path = Path(out_dir) / ("%s_s%d_r%d.json" % (agent_id, stage,
                                                         round_num - 1))
    previous_state = "absent"
    if round_num > 1:
        if previous_path.is_file():
            try:
                previous = json.loads(previous_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                previous = {}
                previous_state = "unreadable"
            before = previous.get("assertion_inventory")
            if isinstance(before, dict) and before:
                previous_state = "read"
                parts.append(_delta_against(before, inventory, str(previous_path)))
            elif previous_state != "unreadable":
                previous_state = "no_inventory"
    if not parts:
        if round_num <= 1:
            reason = "first_round"
        elif previous_state == "unreadable":
            reason = "baseline_unreadable"
        elif previous_state == "no_inventory":
            reason = "baseline_inventory_absent"
        else:
            reason = "no_previous_round"
        return dict(blank, reason=reason)

    removed: set = set()
    moved: set = set()
    for part in parts:
        removed.update(part["removed_nodes"])
        moved.update(part["moved_nodes"])
    moved -= removed          # a node removed against one baseline is not a move
    return {"evaluated": True, "reason": "",
            "baselines": [part["basis"] for part in parts],
            "assertions_removed": max(part["assertions_removed"] for part in parts),
            "assertions_added": max(part["assertions_added"] for part in parts),
            "tests_removed": len([node for node in removed if node not in inventory]),
            "removed_nodes": sorted(removed),
            "moved_nodes": sorted(moved),
            "per_baseline": parts}


def _record_gate_states(result: Dict[str, Any], config: Dict[str, Any]) -> None:
    """COD-11: record which gates were measured, and which could not be.

    The verdict is untouched — `verification_passed` stays the conjunction of the
    booleans, so an unmeasured failing gate still refuses. What changes is the
    record: "could not measure" stops being indistinguishable from "failed", and
    `pass_rate` excludes the unmeasured checks instead of counting them as losses.
    """
    from adverge.convergence import gate_states, pass_rate, unmeasured_checks
    states = gate_states(result, config)
    result["gate_states"] = states
    result["unmeasured_checks"] = unmeasured_checks(result, config)
    result["pass_rate"] = pass_rate(result, config)


def verify_draft(task_id: str, stage: int, round_num: int, agent_id: str,
                 draft: Mapping[str, str], config: Mapping[str, Any],
                 task_dir: Path, *, base=None, timeout: int = 120) -> Dict[str, Any]:
    """Run the full suite against one draft; always returns a VER-5 dict."""
    from adverge.phases.workspace import agent_workspace

    ws = agent_workspace(task_id, stage, round_num, agent_id, base=base)
    draft_text = str(draft.get("text", ""))
    (ws / "draft.md").write_text(draft_text, encoding="utf-8")

    result: Dict[str, Any] = {
        "agent_id": agent_id, "stage": stage, "round": round_num,
        "pytest": 1, "coverage_line": 0.0, "coverage_branch": 0.0,
        "canary_all_failed": False, "mypy_exit": 1, "ruff_exit": 1,
        "cyclomatic_complexity": 999.0, "assertion_strength": 0.0,
        "dead_code_lines": 999, "proof_all_passed": False,
        "property_canary_passed": True, "token_count": int(draft.get("token_count", 0)),
        "submission_time": str(draft.get("submission_time", "")),
        "canonical": False, "tests_present": False, "workspace": str(ws),
    }

    # A workspace is per (stage, round, agent) but agents are reused across
    # rounds in some modes. Without this, a previous draft's src/ and tests/
    # survive into this verification: the stale `src/add.py` from an earlier
    # draft counted as an uncovered module and halved the measured line
    # coverage of a correct submission.
    for name in ("src", "tests"):
        stale = ws / name
        if stale.exists():
            shutil.rmtree(stale, ignore_errors=True)
    for name in ("conftest.py", "materialization.json"):
        stale = ws / name
        if stale.exists():
            stale.unlink(missing_ok=True)

    try:
        manifest = materialize(ws, draft_text)
    except MaterializeError as exc:
        result["error"] = "%s: %s" % (exc.code, exc)
        result["materialization"] = {"ok": False, "code": exc.code,
                                     "detail": str(exc)}
        return result
    result["materialization"] = manifest
    result["canonical"] = True
    result["tests_present"] = not manifest["tests_missing"]

    # PART 384: the verifier follows the primary implementation's language.
    # A TypeScript/Go/Rust draft is not measured with the Python toolchain;
    # an unavailable toolchain is named, never passed silently.
    selection = select_language(manifest)
    language = selection["language"] or "python"
    result["language"] = language
    if language != "python":
        language_result = verify_non_python(
            ws, manifest, timeout=max(int(timeout), 60))
        result["language_verification"] = language_result
        tests = language_result.get("checks", {}).get("tests", {})
        typecheck = language_result.get("checks", {}).get("typecheck", {})
        lint = language_result.get("checks", {}).get("lint", {})
        result["pytest"] = 0 if tests.get("exit") == 0 else int(
            tests.get("exit") or 1)
        result["pytest_output"] = str(tests.get("output") or "")[-1500:]
        result["mypy_exit"] = 0 if (typecheck.get("ran") is not True
                                    or typecheck.get("exit") == 0) else 1
        result["ruff_exit"] = 0 if (lint.get("ran") is not True
                                    or lint.get("exit") == 0) else 1
        result["coverage_line"] = float(language_result.get("coverage_line", 0.0))
        result["coverage_branch"] = float(language_result.get("coverage_branch", 0.0))
        result["coverage_available"] = bool(
            language_result.get("coverage_available", False))
        result["assertion_strength"] = int(
            language_result.get("assertion_strength", 0))
        result["assertion_count"] = result["assertion_strength"]
        result["canary_all_failed"] = False
        result["canary_applicable"] = False
        result["dead_code_lines"] = 0
        result["dead_code_applicable"] = False
        result["cyclomatic_complexity"] = 0.0
        result["complexity_available"] = False
        proof_detail: Dict[str, Any] = {}
        proof_ok = _proof(ws, config, task_dir, detail=proof_detail)[0]
        result["proof"] = proof_detail
        result["proof_all_passed"] = bool(language_result.get("passed")) and proof_ok
        result["verification_passed"] = result["proof_all_passed"]
        result["property_canary"] = {
            "status": "skipped", "examples": 0, "failures": [],
            "reason": "non_python_draft", "callables": [],
        }
        result["property_canary_passed"] = False
        result["property_canary_applicable"] = False
        result["property_canary_reason"] = "non_python_draft"
        result["language_reason"] = str(language_result.get("reason") or "")
        _record_gate_states(result, config)
        out_dir = Path(task_dir) / "verification"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / ("%s_s%d_r%d.json" % (agent_id, stage, round_num))).write_text(
            json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
        return result

    tests_text = "\n".join(
        (ws / path).read_text(encoding="utf-8", errors="replace")
        for path in manifest["tests"] if (ws / path).exists())

    test_run = run_pytest(ws, timeout=timeout)
    result["pytest"] = 0 if test_run["exit"] == 0 else int(test_run["exit"] or 1)
    result["pytest_output"] = test_run["output"][-1500:]

    covers = coverage_validator.measure_coverage(ws, timeout=timeout + 60)
    result["coverage_line"] = covers["coverage_line"]
    result["coverage_branch"] = covers["coverage_branch"]
    result["coverage_available"] = covers["available"]
    result["coverage_output"] = str(covers.get("output") or "")[-1200:]
    result["canary_applicable"] = True
    result["dead_code_applicable"] = True
    result["pytest_timed_out"] = bool(test_run.get("timed_out"))

    canary = canary_injector.evaluate(ws, ws / "src" / "main.py",
                                      seed=int(config.get("property_canary", {}).get("seed", 42)),
                                      timeout=timeout)
    result["canary_all_failed"] = bool(canary["canary_all_failed"])

    scoring = assertion_scorer.score_suite(ws / "tests")
    result["assertion_strength"] = scoring["assertion_strength"]
    result["assertion_count"] = scoring["assertions"]
    # VER-5-R2: the inventory and its diff against the previous round. Recorded
    # on every Python draft; the gate reads it only when `evaluated` is true.
    inventory = assertion_scorer.inventory(ws / "tests")
    result["assertion_inventory"] = inventory
    result["assertion_delta"] = _assertion_delta(
        Path(task_dir) / "verification", agent_id, stage, round_num, inventory)
    # COD-04: necessity needs a *baseline* file set to revert units against, and
    # this phase has none — the workspace is deleted and re-materialised from each
    # draft, so the previous state is not on disk. Recording `unmeasured` with the
    # reason is the honest answer; a number here would be a fabricated one. The
    # measurement runs in `scripts/patch_necessity.py`, where an operator has both
    # trees.
    result["necessity_state"] = "unmeasured"
    result["necessity_reason"] = "no_baseline_file_set"
    implementation_sources = [
        (ws / path).read_text(encoding="utf-8", errors="replace")
        for path in manifest["implementations"] if (ws / path).exists()]
    result["dead_code_lines"] = _dead_code_lines(implementation_sources, tests_text)

    complexity = _complexity(ws)
    result["cyclomatic_complexity"] = complexity["max"]
    result["complexity_available"] = complexity["available"]

    verification_cfg = _verification_cfg(config)
    mypy_cfg = verification_cfg.get("mypy", {})
    mypy_strict = bool(mypy_cfg.get("strict", True))
    mypy_result = (_mypy(ws, mypy_strict)
                   if mypy_cfg.get("enabled", True)
                   else {"exit": 0, "available": True, "output": ""})
    result["mypy_exit"] = mypy_result["exit"]
    result["mypy_strict"] = mypy_strict
    result["mypy_output"] = str(mypy_result.get("output") or "")[-1200:]
    ruff_result = (_ruff(ws) if verification_cfg.get("ruff", {}).get("enabled", True)
                   else {"exit": 0, "available": True, "output": ""})
    result["ruff_exit"] = ruff_result["exit"]
    result["ruff_available"] = ruff_result.get("available", True)
    result["ruff_output"] = str(ruff_result.get("output") or "")[-1200:]
    proof_detail: Dict[str, Any] = {}
    result["proof_all_passed"] = _proof(ws, config, task_dir,
                                        detail=proof_detail)[0]
    result["proof"] = proof_detail
    result["verification_passed"] = result["proof_all_passed"]
    canary = _property_canary_report(ws, config, manifest.get("implementations"))
    result["property_canary"] = canary
    result["property_canary_passed"] = canary.get("status") == "passed"
    result["property_canary_applicable"] = canary.get("status") != "skipped"
    result["property_canary_reason"] = str(canary.get("reason") or "")
    result["verification_passed"] = (
        result["verification_passed"] and result["property_canary_passed"])
    if language == "python":
        from adverge.convergence import gate_verdicts
        result["verification_passed"] = all(
            gate_verdicts(result, config).values())

    _record_gate_states(result, config)
    out_dir = Path(task_dir) / "verification"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / ("%s_s%d_r%d.json" % (agent_id, stage, round_num))).write_text(
        json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    return result


def _verification_cfg(config: Mapping[str, Any]) -> Dict[str, Any]:
    modes = config.get("modes", {}) if isinstance(config, Mapping) else {}
    full = modes.get("swarm_convergence", {}) if isinstance(modes, dict) else {}
    cfg = full.get("verification", {}) if isinstance(full, dict) else {}
    return cfg if isinstance(cfg, dict) else {}


def _property_canary_report(ws: Path, config: Optional[Mapping[str, Any]] = None,
                            sources: Optional[List[str]] = None) -> Dict[str, Any]:
    """PROP-1..4 with a real, bounded, seeded probe over declared callables.

    The old implementation imported Hypothesis and returned ``True`` whether or
    not it existed — a green gate with no evaluation.  Now the existing
    :mod:`adverge.subsystems.property_canary` sampler runs in a child process
    with capped examples and a timeout.  When there is nothing declared to probe
    the result is an explicit ``skipped`` refusal with a reason, never a pass.
    """
    from adverge.subsystems import property_canary

    settings = (config or {}).get("property_canary")
    settings = settings if isinstance(settings, Mapping) else {}
    if settings.get("enabled") is False:
        return {"status": "skipped", "examples": 0, "failures": [],
                "seed": int(settings.get("seed", 42) or 42),
                "reason": "property_canary_disabled", "callables": [],
                "timeout_seconds": 0, "duration_ms": 0}
    seed = int(settings.get("seed", 42) or 42)
    try:
        examples = int(settings.get("max_examples", 50) or 50)
    except (TypeError, ValueError):
        examples = 50
    try:
        timeout_seconds = int(settings.get("timeout_seconds", 30) or 30)
    except (TypeError, ValueError):
        timeout_seconds = 30
    chosen = list(sources or [])
    result = property_canary.run_workspace(
        ws, chosen or None, seed=seed, examples=examples,
        timeout_seconds=max(1, min(timeout_seconds, 30)))
    return result.as_dict()


def _property_canary(ws: Path, config: Optional[Mapping[str, Any]] = None,
                     sources: Optional[List[str]] = None) -> bool:
    """Boolean compatibility face: true only for an evaluated pass."""
    return _property_canary_report(ws, config, sources).get("status") == "passed"


def _proof(ws: Path, config: Mapping[str, Any], task_dir: Path,
           detail: Optional[Dict[str, Any]] = None) -> tuple[bool, bool]:
    """Formal proof: not required unless a claim exists and the gate is enabled.

    The adapter runs inside the draft workspace (never the application root or
    cwd), with configured artifacts/theorem/expected statement/receipt passed
    through when supplied.  The receipt carries the bounded attempt facts and
    generation metadata for ROI visibility.  ``detail`` receives the explicit
    checked-state, so a caller never has to infer from a boolean whether the
    statement was checked, whether a receipt was seen, or why the proof is open.
    """
    import time

    settings = config.get("formal_proof", {}) if isinstance(config, Mapping) else {}
    settings = settings if isinstance(settings, Mapping) else {}
    claim = Path(task_dir) / "claim.txt"
    enabled = bool(settings.get("enabled", False))
    generation = {
        "mode": str(settings.get("generation_mode") or "")[:80],
        "budget_usd": (settings.get("generation_budget")
                       if isinstance(settings.get("generation_budget"), (int, float))
                       else None),
        "auto_enable": bool(settings.get("auto_enable", False)),
    }
    if not (enabled and claim.exists()):
        if detail is not None:
            detail.update({"required": False, "available": False,
                           "state": "not_required", "verified": False,
                           "statement_checked": False,
                           "statement_matches": False,
                           "receipt_present": False, "reasons": [],
                           "timeout_seconds": 0, "duration_ms": 0,
                           "generation": generation})
        return True, False
    try:
        timeout = int(settings.get("timeout_seconds", 30) or 30)
    except (TypeError, ValueError):
        timeout = 30
    timeout = max(1, min(timeout, 120))
    artifacts = settings.get("artifacts") or None
    theorem = settings.get("main_theorem") or settings.get("theorem") or None
    expected_statement = settings.get("expected_statement") or None
    receipt_file = settings.get("receipt_file") or None
    workdir = Path(ws)
    try:
        app_root = Path(__file__).resolve().parents[2]
        if workdir.resolve() == app_root.resolve():
            workdir = Path(task_dir).resolve() / "proof"
    except OSError:
        pass
    try:
        workdir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        if detail is not None:
            detail.update({
                "required": True, "available": False, "state": "spawn_error",
                "verified": False, "statement_checked": False,
                "statement_matches": False, "receipt_present": False,
                "reasons": ["workdir_unwritable: %s" % exc],
                "workdir": str(workdir), "timeout_seconds": timeout,
                "duration_ms": 0, "generation": generation,
            })
        return False, True
    def _resolve(value: Any) -> Any:
        """Resolve a configured relative proof path in ws, else task_dir."""
        try:
            candidate = Path(str(value))
            if candidate.is_absolute():
                return str(candidate)
            if (workdir / candidate).exists():
                return str(candidate)
            if (Path(task_dir) / candidate).exists():
                return str((Path(task_dir) / candidate).resolve())
        except OSError:
            pass
        return value

    if artifacts is not None:
        artifacts = [_resolve(item) for item in
                     (artifacts if isinstance(artifacts, (list, tuple)) else [artifacts])]
    else:
        try:
            from adverge.proof.proof_adapter import ARTIFACT_SUFFIXES
            discovered: List[str] = []
            seen = set()
            for base in (workdir, Path(task_dir)):
                try:
                    entries = sorted(base.iterdir())
                except OSError:
                    continue
                for entry in entries:
                    try:
                        if entry.is_file() and entry.suffix.lower() in ARTIFACT_SUFFIXES:
                            resolved = str(entry.resolve())
                            if resolved not in seen:
                                seen.add(resolved)
                                discovered.append(resolved)
                    except OSError:
                        continue
            if discovered:
                artifacts = discovered[:50]
        except Exception:  # noqa: BLE001 - config/discovery is additive
            pass
    if receipt_file is not None:
        receipt_file = _resolve(receipt_file)
    started = time.monotonic()
    try:
        from adverge.proof.proof_adapter import prove
        kwargs: Dict[str, Any] = {"workdir": workdir, "timeout": timeout}
        if artifacts is not None:
            kwargs["artifacts"] = artifacts
        if theorem is not None:
            kwargs["theorem"] = str(theorem)
        if expected_statement is not None:
            kwargs["expected_statement"] = str(expected_statement)
        if receipt_file is not None:
            kwargs["receipt_file"] = receipt_file
        outcome = prove(claim.read_text(encoding="utf-8"), config, **kwargs)
        duration_ms = int((time.monotonic() - started) * 1000)
        # Part 51: an exit code is not a proof. Only the adapter's verified
        # state proves the claim; `all_passed` is retained as a compatibility
        # alias but is itself derived from that state.
        verified = outcome.get("state") == "proved" \
            and outcome.get("verified") is True
        if detail is not None:
            detail.update({
                "required": True,
                "available": True,
                "state": str(outcome.get("state") or "unverifiable"),
                "verified": bool(outcome.get("verified")),
                "statement_checked": bool(outcome.get("statement_checked")),
                "statement_matches": bool(outcome.get("statement_matches")),
                "receipt_present": bool(
                    (outcome.get("receipt") or {}).get("present")),
                "reasons": [str(reason) for reason in
                            (outcome.get("reasons") or [])][:6],
                "workdir": str(workdir),
                "timeout_seconds": timeout,
                "duration_ms": duration_ms,
                "generation": generation,
            })
        return bool(verified), True
    except Exception as exc:  # noqa: BLE001 - the gate records a refusal
        duration_ms = int((time.monotonic() - started) * 1000)
        if detail is not None:
            detail.update({"required": True, "available": True,
                           "state": "spawn_error", "verified": False,
                           "statement_checked": False,
                           "statement_matches": False,
                           "receipt_present": False,
                           "reasons": [exc.__class__.__name__],
                           "workdir": str(workdir),
                           "timeout_seconds": timeout,
                           "duration_ms": duration_ms,
                           "generation": generation})
        return False, True
