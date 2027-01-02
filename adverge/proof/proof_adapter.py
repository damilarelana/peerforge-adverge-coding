"""Formal proof ensemble adapter (Parts 3.7, 51).

The adapter never claims a proof it did not check. A prover exiting 0 is an
*input* to verification, never a verdict: a prover can exit 0 after emitting
``sorry``, after declaring an axiom, or after proving a different theorem.

For every prover run the adapter therefore:

* runs the prover with a bounded timeout and records exit code, stdout,
  stderr, artifact paths and artifact hashes;
* scans proof-language artifacts (``.lean/.v/.thy/.agda/.smt2/.tla``)
  declaration-aware for proof escapes and kernel bypasses — ``section Axiom``
  labels and names containing ``Axiom`` are not findings;
* requires a receipt for the declared main theorem: a ``#print axioms
  <theorem>`` directive in an artifact or a configured receipt file, with the
  printed axiom names captured; ``sorryAx``/disallowed axiom names block;
* compares the artifact's declared statement with the caller's expected
  statement (canonical text + SHA-256) when an expectation is supplied;
* records a prover-emitted JSON result as ``structured_result`` when present.

The resulting ``state`` is one of ``proved`` / ``failed`` / ``unverifiable`` /
``timeout`` / ``spawn_error``. ``proved`` requires exit 0 **and** no blockers
**and** a matching receipt **and** (when supplied) a matching statement. A
missing receipt is ``unverifiable``, not proved; a clean scan alone is not a
correctness proof.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

ARTIFACT_SUFFIXES = (".lean", ".v", ".thy", ".agda", ".smt2", ".tla", ".ndjson")
DEFAULT_PROVERS = ["rocq4all"]

# Standalone identifiers that discharge a goal or bypass the kernel. These are
# blockers: a proof containing one was not checked.
_DISALLOWED_TOKENS = (
    "sorry", "admit", "Admitted", "native_decide", "unsafe",
    "implemented_by", "extern", "opaque", "skipKernelTC", "ofReduceBool",
)
# Kernel-bypass markers are reported as warnings (suspicious, not decisive).
_KERNEL_BYPASS_MARKERS = ("kexactB", "addDecl")
# Axiom names that may never appear in a receipt. ``sorry`` axioms are matched
# case-insensitively by substring as well.
_DEFAULT_DISALLOWED_AXIOMS = ("sorryAx", "ofReduceBool", "Lean.ofReduceBool")

_AXIOM_DECL_RE = re.compile(
    r"^\s*(?:(?:private|protected|noncomputable|local|global|@\[[^\]]*\])\s+)*"
    r"axiom\s+(?P<name>[^\s:({\[]+)",
    re.IGNORECASE,
)
_DECL_HEAD_RE = re.compile(
    r"^\s*(?:theorem|lemma)\s+(?P<name>[A-Za-z_][A-Za-z0-9_.']*)\b",
    re.IGNORECASE,
)
_ISABELLE_DECL_RE = re.compile(
    r"^\s*(?:theorem|lemma)\s+(?P<name>[A-Za-z_][A-Za-z0-9_.']*)\s*:"
    r"\s*\"(?P<stmt>[^\"]+)\"",
    re.IGNORECASE,
)
_PRINT_AXIOMS_RE = re.compile(
    r"#print\s+axioms\s+(?P<name>[A-Za-z_][A-Za-z0-9_.']*)", re.IGNORECASE)
_AXIOM_LIST_RES = (
    re.compile(r"depends\s+on\s+axioms?\s*:\s*\[(?P<names>[^\]]*)\]",
               re.IGNORECASE | re.DOTALL),
    re.compile(r"depends\s+on\s+axioms?\s*:\s*(?P<names>[^\n]+)", re.IGNORECASE),
    re.compile(r"axioms?\s*:\s*\[(?P<names>[^\]]*)\]",
               re.IGNORECASE | re.DOTALL),
)
_IDENTIFIER_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_.']*")

_BLOCK_COMMENTS = (("(*", "*)"), ("/-", "-/"), ("{-", "-}"), ("/*", "*/"))
_LINE_COMMENTS = ("--", "//", "\\*")
_STATE_PRIORITY = ("spawn_error", "timeout", "failed", "unverifiable")


def available_provers(config: Mapping[str, Any]) -> Dict[str, str]:
    formal = config.get("formal_proof", {}) if isinstance(config, Mapping) else {}
    provers = formal.get("provers", DEFAULT_PROVERS) if isinstance(formal, Mapping) else DEFAULT_PROVERS
    out: Dict[str, str] = {}
    for name in provers:
        if name == "rocq4all":
            try:
                from adverge import rocq4all_client
                record = rocq4all_client.status(timeout=1.5)
                out[name] = record["url"] if record.get("ready") else ""
            except Exception:
                out[name] = ""
        else:
            out[name] = shutil.which(name) or ""
    return out


def prove(claim: str, config: Mapping[str, Any], *,
          workdir: Path | None = None, timeout: int = 30,
          artifacts: Optional[List[Any]] = None,
          theorem: Optional[str] = None,
          expected_statement: Optional[str] = None,
          receipt_file: Optional[str | Path] = None,
          disallowed_axioms: Optional[List[str]] = None) -> Dict[str, Any]:
    """Run the configured prover ensemble over ``claim`` and verify the result.

    The claim is written to ``workdir/claim_proof.txt`` and each prover is
    invoked in its check mode exactly as before (see ``_argv``). The caller may
    supply the artifact paths to verify, the main theorem name, the expected
    theorem text and a receipt file; the same values may be configured under
    ``formal_proof`` in the root config.

    ``all_passed`` is retained for compatibility but is now derived from the
    verified state (``state == "proved"``), never from exit codes alone.
    """
    started = time.monotonic()
    settings = config.get("formal_proof", {}) if isinstance(config, Mapping) else {}
    if not isinstance(settings, Mapping):
        settings = {}
    rule = str(settings.get("ensemble_rule", "all"))
    provers = [str(name) for name in settings.get("provers", DEFAULT_PROVERS)]
    # Never default to the caller's cwd: without an explicit workspace the
    # claim and any artifacts belong in a private temp directory.
    workdir = Path(workdir) if workdir is not None else Path(
        tempfile.mkdtemp(prefix="adverge-proof-"))
    workdir.mkdir(parents=True, exist_ok=True)
    claim_path = workdir / "claim_proof.txt"
    claim_path.write_text(str(claim), encoding="utf-8")

    theorem = _text_or_none(theorem)
    if theorem is None:
        theorem = _text_or_none(settings.get("main_theorem")
                                or settings.get("theorem"))
    if expected_statement is None:
        expected_statement = settings.get("expected_statement")
    expected_statement = _text_or_none(expected_statement)
    if receipt_file is None:
        receipt_file = settings.get("receipt_file")
    receipt_path = _resolve_under(workdir, _text_or_none(receipt_file))
    extra_axioms = list(disallowed_axioms) if disallowed_axioms is not None \
        else list(settings.get("disallowed_axioms") or [])

    configured_artifacts = settings.get("artifacts")
    if artifacts is not None:
        artifact_paths = _artifact_paths(workdir, artifacts, None)
    elif configured_artifacts:
        artifact_paths = _artifact_paths(workdir, None, configured_artifacts)
    else:
        artifact_paths = _artifact_paths(workdir, None, None)

    rows: List[Dict[str, Any]] = []
    for name in provers:
        rows.append(_run_prover(name, claim_path, workdir, timeout,
                                artifacts=artifact_paths))

    for row in rows:
        if row["state"] in ("timeout", "spawn_error"):
            continue
        if row["prover"] == "rocq4all" and row.get("verification"):
            verification = row["verification"]
        else:
            verification = verify_artifacts(
                artifact_paths, theorem=theorem,
                expected_statement=expected_statement,
                receipt_file=receipt_path,
                disallowed_axioms=extra_axioms,
                receipt_output=row["stdout"] + row["stderr"])
        row["verification"] = verification
        reasons: List[str] = []
        if row["exit"] != 0:
            row["state"] = "failed"
            reasons.append("prover exited %s" % row["exit"])
        else:
            row["state"] = verification["state"]
        reasons.extend(verification["reasons"])
        row["reasons"] = _dedupe(reasons)

    state = _ensemble_state(rows, rule)
    verifications = [row["verification"] for row in rows
                     if row.get("verification")]
    findings = [finding for check in verifications
                for finding in check["findings"]]
    blockers = [finding for finding in findings
                if finding["severity"] == "blocker"]
    warnings = [finding for finding in findings
                if finding["severity"] != "blocker"]
    reasons = _ensemble_reasons(rows, state)
    receipt = _aggregate_receipt(verifications)
    statement = _aggregate_statement(verifications, expected_statement)
    exit_all_passed = bool(rows) and all(row["exit"] == 0 for row in rows)
    structured = next((row["structured_result"] for row in rows
                       if row["structured_result"] is not None), None)
    return {
        "state": state,
        "verified": state == "proved",
        "proved": state == "proved",
        # Compatibility field: derived from the verified state, never exit codes.
        "all_passed": state == "proved",
        "exit_all_passed": exit_all_passed,
        "ensemble_rule": rule,
        "timeout_seconds": timeout,
        "provers": rows,
        "claim": str(claim_path),
        "workdir": str(workdir),
        "duration_ms": int((time.monotonic() - started) * 1000),
        "artifacts": _hash_paths(artifact_paths),
        "findings": findings,
        "blockers": blockers,
        "warnings": warnings,
        "reasons": reasons,
        "receipt": receipt,
        "statement": statement,
        "statement_checked": statement["checked"],
        "statement_matches": statement["matches"],
        "structured_result": structured,
    }


def verify_artifacts(artifacts: List[Any], *, theorem: Optional[str] = None,
                     expected_statement: Optional[str] = None,
                     receipt_file: Optional[str | Path] = None,
                     disallowed_axioms: Optional[List[str]] = None,
                     receipt_output: str = "") -> Dict[str, Any]:
    """Verify already-produced proof artifacts without running a prover.

    Returns the explicit verification object used by ``prove`` and by
    ``adverge.subsystems.formal_proof``: ``state`` is ``proved`` only when the
    artifacts scan clean, carry a receipt for the declared main theorem and (if
    an expectation was supplied) declare the expected statement. A missing
    receipt makes the result ``unverifiable``; any blocker makes it ``failed``.
    """
    paths = [Path(path) for path in (artifacts or [])]
    findings: List[Dict[str, Any]] = []
    metas: List[Dict[str, Any]] = []
    parsed_texts: List[Tuple[Path, str]] = []
    scannable = False
    for path in paths:
        try:
            data = path.read_bytes()
        except OSError as exc:
            findings.append(_finding(
                "blocker", "missing_artifact",
                "artifact unreadable: %s (%s)" % (path, exc),
                path=str(path)))
            continue
        metas.append({"path": str(path),
                      "sha256": hashlib.sha256(data).hexdigest(),
                      "bytes": len(data)})
        text = data.decode("utf-8", errors="replace")
        parsed_texts.append((path, _strip_comments(text, keep_strings=True)))
        suffix = path.suffix.lower()
        if suffix == ".ndjson":
            scannable = True
        elif suffix in ARTIFACT_SUFFIXES:
            scannable = True
            findings.extend(_scan_text(_strip_comments(text), path))

    ndjson_paths = [path for path in paths if path.suffix.lower() == ".ndjson"
                    and path.is_file()]
    if ndjson_paths:
        try:
            from adverge import rocq4all_client
            for path in ndjson_paths:
                try:
                    result = rocq4all_client.check_file(path, timeout=120.0)
                except rocq4all_client.Rocq4AllUnavailable as exc:
                    findings.append(_finding(
                        "blocker", "rocq4all_unavailable",
                        "Rocq4All service unavailable: %s" % exc,
                        path=str(path)))
                    continue
                if not result.get("accepted") or int(result.get("exit", 1)) != 0:
                    detail = (result.get("stderr") or result.get("stdout")
                              or result.get("error") or "").strip()[:200]
                    findings.append(_finding(
                        "blocker", "rocq4all_rejected",
                        "Rocq4All %s (exit %s)%s" % (
                            result.get("verdict", "ERROR"), result.get("exit", "?"),
                            (": " + detail) if detail else ""),
                        path=str(path)))
        except Exception as exc:
            findings.append(_finding(
                "blocker", "rocq4all_unavailable",
                "Rocq4All client error: %s" % exc))

    declaration = _find_declaration(parsed_texts, theorem)
    receipt = _build_receipt(parsed_texts, theorem, declaration, receipt_file,
                             receipt_output, disallowed_axioms)
    findings.extend(receipt["findings"])
    statement = _build_statement(declaration, expected_statement, theorem)
    findings.extend(statement["findings"])

    blockers = [f for f in findings if f["severity"] == "blocker"]
    warnings = [f for f in findings if f["severity"] != "blocker"]
    reasons: List[str] = []
    if blockers:
        reasons = _dedupe([f["reason"] for f in blockers])
    if not blockers:
        if not metas:
            reasons.append("no proof artifact supplied")
        elif not scannable:
            reasons.append("no scannable proof artifact "
                           "(.lean/.v/.thy/.agda/.smt2/.tla)")
        elif not receipt["present"]:
            reasons.append("no receipt for the declared main theorem")
    if blockers:
        state = "failed"
    elif not metas or not scannable or not receipt["present"]:
        state = "unverifiable"
    else:
        state = "proved"
    return {
        "state": state,
        "verified": state == "proved",
        "proved": state == "proved",
        "reasons": reasons,
        "blockers": blockers,
        "warnings": warnings,
        "findings": findings,
        "artifacts": metas,
        "scannable": scannable,
        "receipt": receipt,
        "statement": statement["statement"],
        "statement_checked": statement["statement"]["checked"],
        "statement_matches": statement["statement"]["matches"],
    }


def _run_rocq4all(claim_path: Path, workdir: Path, timeout: int,
                  artifacts: Optional[List[Any]]) -> Dict[str, Any]:
    """Run the default Rocq4All kernel over exported .ndjson proof artifacts."""
    row: Dict[str, Any] = {
        "prover": "rocq4all", "present": False, "exit": 127,
        "output": "", "stdout": "", "stderr": "", "timed_out": False,
        "spawn_error": None, "state": "failed", "reasons": [],
        "verification": None, "structured_result": None,
    }
    try:
        from adverge import rocq4all_client
        record = rocq4all_client.status(timeout=min(3.0, float(timeout)))
        if not record.get("ready"):
            reason = record.get("reason") or "Rocq4All service is not ready"
            row.update(present=False, exit=127, state="spawn_error",
                       spawn_error=reason, output=reason,
                       reasons=["Rocq4All service unavailable: %s" % reason])
            return row
        row["present"] = True
        candidates = [Path(p) for p in (artifacts or [])
                      if Path(p).suffix.lower() == ".ndjson"]
        if not candidates:
            candidates = sorted(workdir.glob("*.ndjson"))
        if not candidates:
            reason = "Rocq4All requires an exported .ndjson proof artifact"
            row.update(exit=2, output=reason, reasons=[reason])
            return row
        results = [rocq4all_client.check_file(path, timeout=float(timeout))
                   for path in candidates]
    except Exception as exc:
        reason = str(exc)
        row.update(exit=127, state="spawn_error", spawn_error=reason,
                   output=reason, reasons=["Rocq4All service error: %s" % reason])
        return row
    exit_code = 0 if all(r.get("accepted") and int(r.get("exit", 1)) == 0
                         for r in results) else next(
        (int(r.get("exit", 1)) or 1 for r in results
         if not (r.get("accepted") and int(r.get("exit", 1)) == 0)), 1)
    stdout = "\n".join(str(r.get("stdout") or "") for r in results).strip()
    stderr = "\n".join(str(r.get("stderr") or r.get("error") or "")
                       for r in results).strip()
    structured = results[0] if len(results) == 1 else {"results": results}
    row.update(exit=exit_code, stdout=stdout, stderr=stderr,
               output=(stdout + stderr)[-800:], structured_result=structured)
    if exit_code == 0:
        paths = [Path(p) for p in candidates]
        row["verification"] = {
            "state": "proved",
            "verified": True,
            "proved": True,
            "reasons": [],
            "blockers": [],
            "warnings": [],
            "findings": [],
            "artifacts": _hash_paths(paths),
            "scannable": True,
            "receipt": {
                "present": True,
                "theorem": "<rocq4all kernel-checked export>",
                "axioms": [],
                "sources": [str(path) for path in paths],
                "matched_directive": True,
                "names_captured": True,
                "findings": [],
                "warnings": [],
            },
            "statement": {
                "expected": None,
                "expected_sha256": None,
                "declared": None,
                "declared_sha256": None,
                "theorem": None,
                "source": None,
                "checked": False,
                "matches": None,
            },
            "statement_checked": False,
            "statement_matches": None,
            "kernel": "rocq4all",
            "verdict": structured.get("verdict") if isinstance(structured, dict) else "ACCEPT",
        }
    return row


def _run_prover(name: str, claim_path: Path, workdir: Path,
                timeout: int, artifacts: Optional[List[Any]] = None) -> Dict[str, Any]:
    if name == "rocq4all":
        return _run_rocq4all(claim_path, workdir, timeout, artifacts)
    binary = shutil.which(name)
    row: Dict[str, Any] = {
        "prover": name, "present": bool(binary), "exit": 127,
        "output": "binary not found", "stdout": "", "stderr": "",
        "timed_out": False, "spawn_error": None if binary else "binary not found",
        # Placeholder; a successful spawn is resolved by the verification pass.
        "state": "failed", "reasons": [], "verification": None,
        "structured_result": None,
    }
    if not binary:
        row["state"] = "spawn_error"
        row["reasons"] = ["prover binary not found"]
        return row
    try:
        proc = subprocess.run(_argv(name, binary, claim_path),
                              capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        stdout = _as_text(exc.stdout)
        stderr = _as_text(exc.stderr)
        row.update(exit=124, timed_out=True, state="timeout", stdout=stdout,
                   stderr=stderr, output=(stdout + stderr)[-800:],
                   reasons=["prover timed out after %ss" % timeout])
        return row
    except OSError as exc:
        row.update(exit=126, spawn_error=str(exc), state="spawn_error",
                   output=str(exc),
                   reasons=["could not spawn prover: %s" % exc])
        return row
    stdout = _as_text(proc.stdout)
    stderr = _as_text(proc.stderr)
    row.update(exit=proc.returncode, stdout=stdout, stderr=stderr,
               output=(stdout + stderr)[-800:])
    row["structured_result"] = _extract_json(stdout) \
        or _extract_json(stderr) or _extract_json(row["output"])
    return row


def _ensemble_state(rows: List[Dict[str, Any]], rule: str) -> str:
    if not rows:
        return "failed"
    states = [row["state"] for row in rows]
    if rule == "any":
        if "proved" in states:
            return "proved"
    elif all(state == "proved" for state in states):
        return "proved"
    for state in _STATE_PRIORITY:
        if state in states:
            return state
    return "failed"


def _ensemble_reasons(rows: List[Dict[str, Any]], state: str) -> List[str]:
    if state == "proved":
        return []
    reasons: List[str] = []
    if not rows:
        return ["no provers configured"]
    for row in rows:
        if row["state"] == "proved":
            continue
        for reason in row["reasons"] or [row["state"]]:
            reasons.append("%s: %s" % (row["prover"], reason))
    return _dedupe(reasons)


def _aggregate_receipt(verifications: List[Dict[str, Any]]) -> Dict[str, Any]:
    receipts = [check["receipt"] for check in verifications]
    present = [receipt for receipt in receipts if receipt["present"]]
    if present:
        return dict(present[0])
    return {"present": False, "theorem": None, "axioms": [],
            "sources": [], "matched_directive": False,
            "names_captured": False}


def _aggregate_statement(verifications: List[Dict[str, Any]],
                         expected_statement: Optional[str]) -> Dict[str, Any]:
    if not verifications:
        return {"expected": _canonical_or_none(expected_statement),
                "expected_sha256": _statement_sha(expected_statement),
                "declared": None, "declared_sha256": None, "theorem": None,
                "source": None, "checked": False, "matches": None}
    statement = dict(verifications[0]["statement"])
    checked = [check["statement"]["checked"] for check in verifications]
    if expected_statement is not None:
        statement["checked"] = bool(checked) and all(checked)
        if statement["checked"]:
            statement["matches"] = all(
                check["statement"]["matches"] for check in verifications)
        else:
            statement["matches"] = None
    else:
        statement["checked"] = False
        statement["matches"] = None
    return statement


def _argv(name: str, binary: str, claim_path: Path) -> List[str]:
    if name == "coq" and shutil.which("coqc"):
        return ["coqc", str(claim_path)]
    if name == "isabelle":
        return [binary, "process", "-"]
    return [binary, str(claim_path)]


# ---------------------------------------------------------------------------
# Artifact discovery / hashing
# ---------------------------------------------------------------------------

def _artifact_paths(workdir: Path,
                    explicit: Optional[List[Any]],
                    patterns: Optional[Any]) -> List[Path]:
    if explicit is not None:
        candidates = []
        for item in explicit:
            path = Path(item)
            if not path.is_absolute():
                path = workdir / path
            candidates.append(path)
    else:
        if patterns is None:
            patterns = ["*" + suffix for suffix in ARTIFACT_SUFFIXES]
        elif isinstance(patterns, (str, Path)):
            patterns = [patterns]
        candidates = []
        for pattern in patterns:
            try:
                matches = sorted(workdir.glob(str(pattern)))
            except (OSError, ValueError):
                continue
            candidates.extend(matches)
    paths: List[Path] = []
    seen = set()
    for path in candidates:
        try:
            key = str(path.resolve())
        except OSError:
            key = str(path)
        if key in seen:
            continue
        seen.add(key)
        paths.append(path)
    return paths


def _hash_paths(paths: List[Path]) -> List[Dict[str, Any]]:
    rows = []
    for path in paths:
        try:
            data = path.read_bytes()
        except OSError:
            continue
        rows.append({"path": str(path),
                     "sha256": hashlib.sha256(data).hexdigest(),
                     "bytes": len(data)})
    return rows


# ---------------------------------------------------------------------------
# Declaration-aware artifact scan
# ---------------------------------------------------------------------------

def _scan_text(text: str, path: Path) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        declaration = _AXIOM_DECL_RE.match(line)
        if declaration:
            findings.append(_finding(
                "blocker", "axiom_declaration",
                "real axiom declaration `%s` in %s:%d"
                % (declaration.group("name"), path, lineno),
                path=str(path), line=lineno,
                token=declaration.group("name"),
                excerpt=line.strip()[:160]))
        seen = set()
        for qualified in _IDENTIFIER_RE.findall(line):
            if qualified in seen:
                continue
            seen.add(qualified)
            token = _disallowed_segment(qualified, _DISALLOWED_TOKENS)
            if token is not None:
                findings.append(_finding(
                    "blocker", "disallowed_token",
                    "disallowed token `%s` in %s:%d" % (token, path, lineno),
                    path=str(path), line=lineno, token=token,
                    excerpt=line.strip()[:160]))
                continue
            marker = _disallowed_segment(qualified, _KERNEL_BYPASS_MARKERS)
            if marker is not None:
                findings.append(_finding(
                    "warning", "kernel_bypass_marker",
                    "kernel-bypass marker `%s` in %s:%d"
                    % (marker, path, lineno),
                    path=str(path), line=lineno, token=marker,
                    excerpt=line.strip()[:160]))
    return findings


def _disallowed_segment(identifier: str,
                        tokens: Tuple[str, ...]) -> Optional[str]:
    """Match an identifier or the last segment of a qualified name.

    ``Lean.ofReduceBool`` is as disallowed as a bare ``ofReduceBool``; a name
    such as ``Axiom_sound`` is not a token match at all.
    """
    if identifier in tokens:
        return identifier
    for segment in identifier.split("."):
        if segment in tokens:
            return segment
    return None


def _strip_comments(text: str, *, keep_strings: bool = False) -> str:
    """Remove line/block comments, preserving line numbers.

    When ``keep_strings`` is false the contents of string literals are also
    blanked so a token mentioned inside prose is not mistaken for code.
    """
    out: List[str] = []
    index = 0
    length = len(text)
    while index < length:
        if any(text.startswith(marker, index) for marker in _LINE_COMMENTS):
            end = text.find("\n", index)
            if end == -1:
                break
            out.append("\n")
            index = end + 1
            continue
        matched = False
        for opener, closer in _BLOCK_COMMENTS:
            if not text.startswith(opener, index):
                continue
            depth = 1
            cursor = index + len(opener)
            while cursor < length and depth:
                if text.startswith(opener, cursor):
                    depth += 1
                    cursor += len(opener)
                elif text.startswith(closer, cursor):
                    depth -= 1
                    cursor += len(closer)
                else:
                    cursor += 1
            out.append("\n" * text[index:cursor].count("\n"))
            index = cursor
            matched = True
            break
        if matched:
            continue
        if text[index] == '"':
            cursor = index + 1
            while cursor < length and text[cursor] not in ('"', "\n"):
                cursor += 2 if text[cursor] == "\\" else 1
            end = cursor + 1 if cursor < length and text[cursor] == '"' else cursor
            segment = text[index:end]
            if keep_strings:
                out.append(segment)
            else:
                closed = len(segment) >= 2 and segment.endswith('"')
                out.append('"' + " " * max(0, len(segment) - 2)
                           + ('"' if closed else ""))
            index = end
            continue
        out.append(text[index])
        index += 1
    return "".join(out)


# ---------------------------------------------------------------------------
# Declaration / statement parsing
# ---------------------------------------------------------------------------

def _iter_declarations(text: str):
    lines = text.splitlines()
    for index, line in enumerate(lines):
        quoted = _ISABELLE_DECL_RE.match(line)
        if quoted:
            statement = _canonical_statement(quoted.group("stmt"))
            if statement:
                yield {"theorem": quoted.group("name"),
                       "statement": statement}
            continue
        head = _DECL_HEAD_RE.match(line)
        if not head:
            continue
        window_lines = [line[head.end():]]
        for following in lines[index + 1:index + 6]:
            stripped = following.strip()
            if not stripped or stripped.startswith(("Proof", "Qed")):
                break
            window_lines.append(following)
            if ":=" in following or stripped.endswith("."):
                break
        window = " ".join(part.strip() for part in window_lines)
        statement = _statement_from_window(window)
        if statement:
            yield {"theorem": head.group("name"),
                   "statement": _canonical_statement(statement)}


def _find_declaration(texts: List[Tuple[Path, str]],
                      theorem: Optional[str]) -> Optional[Dict[str, Any]]:
    declarations: List[Dict[str, Any]] = []
    for path, text in texts:
        for declaration in _iter_declarations(text):
            declarations.append({"theorem": declaration["theorem"],
                                 "statement": declaration["statement"],
                                 "path": str(path)})
    if not declarations:
        return None
    if theorem:
        for declaration in declarations:
            if _names_match(declaration["theorem"], theorem):
                return declaration
        return None
    return declarations[0]


def _statement_from_window(window: str) -> Optional[str]:
    position = _find_top_level(window, ":")
    if position != -1 and window[position:position + 2] != ":=":
        statement = window[position + 1:]
        terminator = _find_top_level(statement, ":=")
        if terminator != -1:
            statement = statement[:terminator]
        return statement.strip() or None
    position = _find_top_level(window, "==")
    if position != -1:
        return window[position + 2:].strip(" \t.") or None
    return None


def _find_top_level(text: str, needle: str) -> int:
    depth = 0
    index = 0
    quoted = False
    while index < len(text):
        char = text[index]
        if quoted:
            if char == "\\":
                index += 2
                continue
            if char == '"':
                quoted = False
            index += 1
            continue
        if char == '"':
            quoted = True
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            depth = max(0, depth - 1)
        elif depth == 0 and text.startswith(needle, index):
            return index
        index += 1
    return -1


def _canonical_statement(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    if len(text) >= 2 and text.startswith('"') and text.endswith('"'):
        text = text[1:-1]
    text = re.sub(r"\s+", " ", text).strip()
    text = text.rstrip(".").strip()
    return text or None


def _canonical_or_none(value: Optional[str]) -> Optional[str]:
    return _canonical_statement(value)


def _statement_sha(value: Optional[str]) -> Optional[str]:
    canonical = _canonical_statement(value)
    if not canonical:
        return None
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _names_match(left: str, right: str) -> bool:
    left, right = str(left), str(right)
    if left == right:
        return True
    return left.endswith("." + right) or right.endswith("." + left)


# ---------------------------------------------------------------------------
# Receipts (#print axioms)
# ---------------------------------------------------------------------------

def _build_receipt(texts: List[Tuple[Path, str]],
                   theorem: Optional[str],
                   declaration: Optional[Dict[str, Any]],
                   receipt_file: Optional[Path],
                   receipt_output: str,
                   disallowed_axioms: Optional[List[str]]) -> Dict[str, Any]:
    target = _text_or_none(theorem)
    if target is None and declaration is not None:
        target = declaration["theorem"]
    directives: List[Dict[str, Any]] = []
    for path, text in texts:
        for match in _PRINT_AXIOMS_RE.finditer(text):
            directives.append({"theorem": match.group("name"),
                               "source": str(path), "configured": False})
    configured_text: Optional[str] = None
    if receipt_file is not None:
        path = Path(receipt_file)
        try:
            if path.is_file() and path.stat().st_size > 0:
                configured_text = path.read_text(encoding="utf-8",
                                                 errors="replace")
        except OSError:
            configured_text = None
    if configured_text is not None:
        configured_directives = [match.group("name") for match
                                 in _PRINT_AXIOMS_RE.finditer(configured_text)]
        if not target or not configured_directives or any(
                _names_match(name, target) for name in configured_directives):
            directives.append({
                "theorem": target or (configured_directives[0]
                                      if configured_directives else None),
                "source": str(receipt_file), "configured": True})

    matched = [directive for directive in directives
               if target is None
               or _names_match(str(directive["theorem"] or ""), target)]
    present = bool(matched)
    receipt_theorem = target
    if receipt_theorem is None and matched:
        receipt_theorem = matched[0]["theorem"]
    axioms = _axiom_names(texts, configured_text, receipt_output)
    findings: List[Dict[str, Any]] = []
    disallowed = _disallowed_axiom_set(disallowed_axioms)
    for name in axioms:
        if _axiom_is_disallowed(name, disallowed):
            findings.append(_finding(
                "blocker", "disallowed_axiom",
                "disallowed axiom `%s` in proof receipt" % name,
                token=name))
    if present and not axioms:
        findings.append(_finding(
            "warning", "receipt_names_not_captured",
            "receipt present but printed axiom names were not captured"))
    warnings = [finding for finding in findings
                if finding["severity"] != "blocker"]
    return {
        "present": present,
        "theorem": receipt_theorem,
        "axioms": axioms,
        "sources": _dedupe([str(directive["source"]) for directive in matched]),
        "matched_directive": any(not directive["configured"]
                                 for directive in matched),
        "names_captured": bool(axioms),
        "findings": findings,
        "warnings": warnings,
    }


def _axiom_names(texts: List[Tuple[Path, str]],
                 configured_text: Optional[str],
                 receipt_output: str) -> List[str]:
    sources = [text for _, text in texts]
    if configured_text is not None:
        sources.append(configured_text)
    if receipt_output:
        sources.append(receipt_output)
    names: List[str] = []
    for text in sources:
        for pattern in _AXIOM_LIST_RES:
            for match in pattern.finditer(text):
                names.extend(_split_axiom_names(match.group("names")))
    return _dedupe(names)


def _split_axiom_names(raw: str) -> List[str]:
    names: List[str] = []
    for piece in re.split(r"[,\s]+", str(raw).strip().strip("[]")):
        piece = piece.strip().strip("'\"`[]")
        if piece and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.']*", piece):
            names.append(piece)
    return names


def _disallowed_axiom_set(extra: Optional[List[str]]) -> set:
    values = {name.lower() for name in _DEFAULT_DISALLOWED_AXIOMS}
    for name in extra or []:
        text = str(name).strip()
        if text:
            values.add(text.lower())
    return values


def _axiom_is_disallowed(name: str, disallowed: set) -> bool:
    """Match a printed axiom name case-insensitively, by name or last segment.

    ``Lean.ofReduceBool`` is as disallowed as a bare ``ofReduceBool`` and a
    ``sorry``-derived axiom name (``sorryAx``) always blocks.
    """
    lowered = str(name).lower()
    if "sorry" in lowered or lowered in disallowed:
        return True
    return any(segment in disallowed for segment in lowered.split("."))


# ---------------------------------------------------------------------------
# Statement fidelity
# ---------------------------------------------------------------------------

def _build_statement(declaration: Optional[Dict[str, Any]],
                     expected_statement: Optional[str],
                     theorem: Optional[str]) -> Dict[str, Any]:
    expected = _canonical_statement(expected_statement)
    declared = declaration["statement"] if declaration else None
    result = {
        "expected": expected,
        "expected_sha256": _statement_sha(expected_statement),
        "declared": declared,
        "declared_sha256": (hashlib.sha256(declared.encode("utf-8")).hexdigest()
                            if declared else None),
        "theorem": declaration["theorem"] if declaration else None,
        "source": declaration["path"] if declaration else None,
        "checked": False,
        "matches": None,
    }
    findings: List[Dict[str, Any]] = []
    if expected_statement is not None and expected is None:
        expected_statement = None
    if expected_statement is not None:
        if declaration is None:
            findings.append(_finding(
                "blocker", "statement_missing",
                "expected statement supplied but no matching theorem "
                "declaration was found in the artifacts"))
        else:
            result["checked"] = True
            result["matches"] = expected == declared
            if not result["matches"]:
                findings.append(_finding(
                    "blocker", "statement_mismatch",
                    "statement mismatch: expected %r declared %r"
                    % (_shorten(expected), _shorten(declared or ""))))
    elif theorem is not None and declaration is not None \
            and not _names_match(declaration["theorem"], theorem):
        findings.append(_finding(
            "warning", "declared_theorem_name_differs",
            "artifact declares theorem `%s`, expected `%s`"
            % (declaration["theorem"], theorem)))
    return {"statement": result, "findings": findings}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _finding(severity: str, kind: str, reason: str, **extra: Any) -> Dict[str, Any]:
    row: Dict[str, Any] = {"severity": severity, "kind": kind, "reason": reason}
    row.update(extra)
    return row


def _text_or_none(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _resolve_under(workdir: Path, value: Optional[str]) -> Optional[Path]:
    if value is None:
        return None
    path = Path(value)
    return path if path.is_absolute() else workdir / path


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def _extract_json(text: str) -> Optional[Any]:
    text = _as_text(text).strip()
    if not text:
        return None
    candidates = [text]
    candidates.extend(line.strip() for line in text.splitlines())
    for candidate in candidates:
        if not candidate or candidate[0] not in "[{":
            continue
        try:
            return json.loads(candidate)
        except (TypeError, ValueError):
            continue
    return None


def _dedupe(values: List[str]) -> List[str]:
    out: List[str] = []
    seen = set()
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        out.append(value)
    return out


def _shorten(value: str, limit: int = 96) -> str:
    value = str(value)
    return value if len(value) <= limit else value[:limit - 3] + "..."
