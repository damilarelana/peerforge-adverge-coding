"""Local research session (Part 361).

The caller that ties the retrieval primitives together without opening the
network: supplied evidence enters a session registry, the cascade selects it in
cost order, provenance and budget are recorded, and claims can be verified
against the same registry.

Why "supplied evidence": the service must be usable offline and in tests. A
caller that has already fetched sources (or a local knowledge store) hands them
in; the cascade's memory stage is then a real stage with real records, not a
mock. Network connectors remain injected and are not constructed here.

Stdlib only. No network. No placeholders.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Sequence

from adverge.eval import wavefunction_bench
from adverge.microarch import budget_meter

from .cascade import ResearchCascade
from .compounding import BlindSpotAtlas, MageroCycle, ResearchObservatory
from .source_registry import SourceRecord, SourceRegistry
from .verify_claim import falsify, judge, propose

MAX_EVIDENCE = 200
MAX_TEXT_CHARS = 100_000
DEFAULT_ENVELOPE_USD = 0.50
LOCK_STALE_SECONDS = 3600


class SessionError(ValueError):
    """The request cannot form a session; the message names the field."""


def _root(root: Path | str | None) -> Path:
    return Path(root) if root is not None else Path(__file__).resolve().parents[2]


def _records(evidence: Sequence[Dict]) -> List[SourceRecord]:
    if not isinstance(evidence, (list, tuple)):
        raise SessionError("evidence must be a list")
    if len(evidence) > MAX_EVIDENCE:
        raise SessionError("evidence exceeds %d records" % MAX_EVIDENCE)
    records: List[SourceRecord] = []
    for index, row in enumerate(evidence):
        if not isinstance(row, dict):
            raise SessionError("evidence[%d] must be an object" % index)
        try:
            record = SourceRecord.from_dict(row)
        except (TypeError, ValueError) as exc:
            raise SessionError("evidence[%d]: %s" % (index, exc)) from exc
        if len(record.text) > MAX_TEXT_CHARS:
            raise SessionError("evidence[%d].text exceeds %d characters"
                               % (index, MAX_TEXT_CHARS))
        records.append(record)
    return records


def _sources_path(task_id: str, root: Path | str | None) -> Path:
    return _root(root) / "tasks" / task_id / "research" / "sources.json"


def _state_path(task_id: str, root: Path | str | None) -> Path:
    return _root(root) / "tasks" / task_id / "research" / "session_state.json"


def _read_state(task_id: str, root: Path | str | None) -> Optional[Dict]:
    try:
        data = json.loads(_state_path(task_id, root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write_state(task_id: str, root: Path | str | None, state: Dict) -> None:
    path = _state_path(task_id, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    state = dict(state, updated_at=time.time())
    fd, temporary = tempfile.mkstemp(dir=str(path.parent), prefix=".state-",
                                     suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(state, handle, indent=2, sort_keys=True)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _evidence_hash(records: Sequence[SourceRecord]) -> str:
    canonical = json.dumps([record.to_dict() for record in records],
                           sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def _lock_is_stale(path: Path) -> bool:
    """A lock is stale when its owner is gone or it is older than an hour."""
    try:
        stat = path.stat()
    except OSError:
        return True
    if time.time() - stat.st_mtime > LOCK_STALE_SECONDS:
        return True
    try:
        pid = int(path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return False
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    return False


@contextlib.contextmanager
def _task_lock(task_id: str, root: Path | str | None) -> Iterator[None]:
    """One writer per task (E226). A stale lock is reclaimed, a live one is not.

    `O_EXCL` is atomic; a crashed writer leaves a pid and mtime behind, so the
    next caller can tell "owner is gone" from "another process is working".
    """
    path = _sources_path(task_id, root).parent / ".lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = None
    for attempt in range(2):
        try:
            handle = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError as exc:
            if attempt == 0 and _lock_is_stale(path):
                try:
                    path.unlink()
                except OSError:
                    pass
                continue
            raise SessionError(
                "locked: %s has an active research writer" % task_id) from exc
    if handle is None:
        raise SessionError("locked: %s has an active research writer" % task_id)
    try:
        os.write(handle, str(os.getpid()).encode("ascii"))
        yield
    finally:
        os.close(handle)
        try:
            path.unlink()
        except OSError:
            pass


def _compounding(task_id: str, result, query: str, root: Path | str | None,
                 config: Optional[Dict]) -> Dict:
    """Record this session through Magero → Observatory/Atlas.

    Compounding observes; it never gates. A write error is returned, not raised.
    """
    comp = (config or {}).get("compounding") or {}
    base = _root(root)
    obs_cfg = comp.get("observatory") or {}
    atlas_cfg = comp.get("blind_spots") or {}
    magero_cfg = comp.get("magero") or {}
    cycle = MageroCycle(
        base / str(magero_cfg.get("state_path",
                                  "ledger/research/magero_state.json")),
        cycle_length=int(magero_cfg.get("cycle_length", 10)),
        observatory=ResearchObservatory(
            base / str(obs_cfg.get("data_dir", "ledger/research/observatory")),
            min_samples=int(obs_cfg.get("min_samples", 5))),
        atlas=BlindSpotAtlas(
            base / str(atlas_cfg.get("data_dir", "ledger/research/blind_spots")),
            min_confidence=float(atlas_cfg.get("min_confidence", 0.5)),
            warn_count=int(atlas_cfg.get("warn_count", 3)),
            refuse_count=int(atlas_cfg.get("refuse_count", 5)),
            refuse_enabled=bool(atlas_cfg.get("refuse_enabled", False))))
    row = {
        "task_id": task_id,
        "question": str(query),
        "phase": result.stage,
        "status": "completed" if result.ok else "halted",
        "halted_reason": (result.reason or "no_evidence") if not result.ok else "",
        "sub_questions": [{"rounds": [{"records": [
            {"retrieved_by": record.retrieved_by, "verdict": record.verdict,
             "evidence_level": record.evidence_level}
            for record in result.records]}]}],
    }
    return cycle.record_session(row)


def run_cascade(task_id: str, query: str, evidence: Sequence[Dict],
                root: Path | str | None = None,
                identifiers: Optional[Sequence[str]] = None,
                envelope_usd: float = DEFAULT_ENVELOPE_USD,
                compounding_config: Optional[Dict] = None,
                connectors: Optional[Dict] = None,
                web=None, resume: bool = False) -> Dict:
    """Run the memory stage over supplied evidence and record the session.

    Records that are retracted or carry an injection marker are kept in the
    registry but are never *selected* for a draft (they are not promotable), so
    the cascade can still report that it saw them.

    The session is checkpointed before it runs. If the attempt raises, or every
    configured adapter fails (a partition), the state is `halted` and the next
    call with `resume=True` retries with the same query/evidence instead of
    losing the session (E221). A completed state is never overwritten by a
    resume: `resume` on anything but a halted session is an error.
    """
    task_id = str(task_id or "").strip()
    if not task_id:
        raise SessionError("task_id is required")
    previous = _read_state(task_id, root) if resume else None
    if resume:
        if not previous or previous.get("status") != "halted":
            raise SessionError("nothing to resume for %s" % task_id)
        query = query or str(previous.get("query") or "")
        if not evidence:
            try:
                saved = json.loads(_sources_path(task_id, root).read_text(
                    encoding="utf-8"))
                evidence = saved.get("records") or []
            except (OSError, ValueError):
                evidence = []
    records = _records(evidence)
    attempts = int(previous.get("attempts", 0)) + 1 if previous else 1
    meter = budget_meter.BudgetMeter(task_id, envelope_usd=envelope_usd,
                                     root=root)
    try:
        meter.guard()
    except budget_meter.BudgetExhausted as exc:
        raise SessionError("budget_exhausted: %s" % exc) from exc
    with _task_lock(task_id, root):
        _write_state(task_id, root, {
            "task_id": task_id, "status": "running", "query": str(query),
            "attempts": attempts, "evidence_hash": _evidence_hash(records),
            "stage": "none", "reason": ""})
        try:
            registry = SourceRegistry()
            for record in records:
                registry.add(record)

            def memory(_query: str) -> List[SourceRecord]:
                return [record for record in registry.all() if record.promotable]

            result = ResearchCascade(memory=memory, scholarly=connectors,
                                     web=web).retrieve(
                query, identifiers=list(identifiers or []))
            payload = {
                "task_id": task_id,
                "query": str(query),
                "cascade": result.to_dict(),
                "records": [record.to_dict() for record in registry.all()],
                "excerpts": [record.excerpt() for record in result.records],
                "selected": [record.id for record in result.records],
            }
            path = _sources_path(task_id, root)
            path.write_text(json.dumps(payload, indent=2, sort_keys=True),
                            encoding="utf-8")

            invocation = wavefunction_bench.new_invocation_id()
            wavefunction_bench.record(wavefunction_bench.PsiEigenstate(
                task_id=task_id, invocation_id=invocation, phase="cascade",
                stage=result.stage,
                detail={"records": len(result.records),
                        "searched": list(result.searched),
                        "partial": result.partial}), root=root)
            # No priced source ran, so the measured spend of this call is zero.
            # The call count is still real; that is the point of `measured`.
            meter.record(0.0, "local")
            payload["invocation_id"] = invocation
            try:
                payload["compounding"] = _compounding(
                    task_id, result, query, root, compounding_config)
            except OSError as exc:
                # Compounding observes; a disk error is reported, never a gate.
                payload["compounding"] = {"error": type(exc).__name__}
        except Exception as exc:
            _write_state(task_id, root, {
                "task_id": task_id, "status": "halted", "query": str(query),
                "attempts": attempts, "evidence_hash": _evidence_hash(records),
                "stage": "none", "reason": "exception",
                "error": type(exc).__name__})
            raise

        # Every configured adapter failing is a partition, not an empty result:
        # the session stays resumable instead of pretending the search finished.
        partition = bool(not result.ok and result.failing_adapters)
        state = {
            "task_id": task_id,
            "status": "halted" if partition else "completed",
            "query": str(query),
            "attempts": attempts,
            "evidence_hash": _evidence_hash(records),
            "stage": result.stage,
            "reason": ("partition: every adapter failed"
                       if partition else (result.reason or "")),
            "resumable": partition,
        }
        _write_state(task_id, root, state)
        payload["session"] = state
        return payload


def verify_claims(task_id: str, claims: Sequence[Dict],
                  root: Path | str | None = None,
                  proposer_agent: str = "proposer",
                  falsifier_agent: str = "falsifier",
                  judge_agent: str = "judge") -> Dict:
    """Verify claims against the registry saved by the last cascade."""
    task_id = str(task_id or "").strip()
    if not task_id:
        raise SessionError("task_id is required")
    if not isinstance(claims, (list, tuple)) or not claims:
        raise SessionError("claims must be a non-empty list")
    if len(claims) > MAX_EVIDENCE:
        raise SessionError("claims exceeds %d entries" % MAX_EVIDENCE)
    path = _sources_path(task_id, root)
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SessionError("no readable session for %s: %s"
                           % (task_id, type(exc).__name__)) from exc

    registry = SourceRegistry()
    for row in saved.get("records") or []:
        registry.add(SourceRecord.from_dict(row))

    results = []
    for index, claim in enumerate(claims):
        if not isinstance(claim, dict) or not str(claim.get("text") or "").strip():
            raise SessionError("claims[%d].text is required" % index)
        citation = str(claim.get("citation_id") or "")
        try:
            sentence = int(claim.get("sentence", index))
        except (TypeError, ValueError) as exc:
            raise SessionError("claims[%d].sentence must be an integer" % index) from exc
        verification = propose(
            str(saved.get("query") or ""), registry, proposer_agent,
            str(claim["text"]), citation, sentence)
        if verification.unverified_reason:
            # `judge()` resolves probe contradictions; it cannot turn an
            # unresolved citation into a survived claim.
            results.append({
                "sentence": verification.claim.sentence,
                "claim": verification.claim.claim,
                "citation": verification.claim.source,
                "support": verification.claim.support,
                "refutation": verification.claim.refutation,
                "verdict": verification.verdict,
                "judge_agent": verification.judge_agent,
                "unverified_reason": verification.unverified_reason,
            })
            continue
        queries = [str(q) for q in (claim.get("probes") or [])]
        if queries:
            falsify(verification, queries, falsifier_agent)
        probe_results = claim.get("probe_results") or []
        if not isinstance(probe_results, list):
            raise SessionError("claims[%d].probe_results must be a list" % index)
        try:
            judge(verification, probe_results, judge_agent, proposer_agent)
        except ValueError as exc:
            raise SessionError("claims[%d]: %s" % (index, exc)) from exc
        results.append({
            "sentence": verification.claim.sentence,
            "claim": verification.claim.claim,
            "citation": verification.claim.source,
            "support": verification.claim.support,
            "refutation": verification.claim.refutation,
            "verdict": verification.verdict,
            "judge_agent": verification.judge_agent,
            "unverified_reason": verification.unverified_reason,
        })
    out = {
        "task_id": task_id,
        "proposer_agent": proposer_agent,
        "falsifier_agent": falsifier_agent,
        "judge_agent": judge_agent,
        "claims": results,
        "survived": sum(1 for row in results if row["verdict"] == "survived"),
        "refuted": sum(1 for row in results if row["verdict"] == "refuted"),
    }
    (path.parent / "verification.json").write_text(
        json.dumps(out, indent=2, sort_keys=True), encoding="utf-8")
    return out


__all__ = ["SessionError", "MAX_EVIDENCE", "MAX_TEXT_CHARS", "run_cascade",
           "verify_claims"]
