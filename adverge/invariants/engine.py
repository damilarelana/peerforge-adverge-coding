"""Invariant engine (Parts 12, 308): named predicates, one report shape.

Invariants are data. A predicate returns ``(ok, detail)``; the engine evaluates
a registry and reports every failure, not just the first, so one run shows the
whole picture.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Tuple

Check = Callable[[], Tuple[bool, str]]


@dataclass(frozen=True)
class Invariant:
    id: str
    statement: str
    check: Check
    severity: str = "high"


class InvariantEngine:
    def __init__(self, invariants: Iterable[Invariant] | None = None):
        self._invariants: List[Invariant] = list(invariants or [])
        self._seen = {inv.id for inv in self._invariants}

    def register(self, invariant: Invariant) -> None:
        if invariant.id in self._seen:
            raise ValueError("duplicate invariant id: %s" % invariant.id)
        self._invariants.append(invariant)
        self._seen.add(invariant.id)

    def run(self) -> Dict[str, object]:
        results = []
        for invariant in self._invariants:
            try:
                ok, detail = invariant.check()
            except Exception as exc:  # an exploding check is a failed check
                ok, detail = False, "%s: %s" % (type(exc).__name__, exc)
            results.append({"id": invariant.id, "ok": bool(ok),
                            "severity": invariant.severity,
                            "statement": invariant.statement,
                            "detail": detail})
        failed = [row for row in results if not row["ok"]]
        return {"ok": not failed, "checked": len(results),
                "failed": failed, "results": results}


def core_invariants(root: Path) -> List[Invariant]:
    """The build-level invariants this repository can verify offline."""

    def modes_exist() -> Tuple[bool, str]:
        from adverge.modes.registry import PORTED_MODES
        from adverge.orchestrator import MODES
        return (set(MODES) == set(PORTED_MODES),
                "%d registered modes" % len(MODES))

    def config_valid() -> Tuple[bool, str]:
        from adverge.config_loader import load_global_config, validate_config
        validate_config(load_global_config())
        return True, "config schema valid"

    def no_forbidden_agents() -> Tuple[bool, str]:
        from adverge.config_loader import load_global_config
        from adverge.orchestrator import validate_pool
        validate_pool(load_global_config())
        return True, "pool clean"

    def ledger_layout() -> Tuple[bool, str]:
        from adverge.ledger import ledger_path
        stage = ledger_path("stage", "x", root=root)
        rsi = ledger_path("rsi", "x", root=root)
        return (stage.parent.name == "stages" and rsi.parent.name == "rsi",
                "ledger directories are canonical")

    def research_modules() -> Tuple[bool, str]:
        from adverge.eval import wavefunction_bench  # noqa: F401
        from adverge.microarch import budget_meter, target_metrics  # noqa: F401
        from adverge.retrieval import (augment, cascade, compounding, eval_rigor,
                                       microarch_probe, source_registry,
                                       verify_claim)
        return True, "research modules import"

    def research_config() -> Tuple[bool, str]:
        from adverge.config_loader import load_global_config
        config = load_global_config()
        block = config.get("retrieval")
        if not isinstance(block, dict):
            return False, "retrieval block missing"
        target = block.get("target_metric") or {}
        if target.get("enabled") and (not target.get("name")
                                      or target.get("value") is None):
            return False, "target_metric enabled without name/value"
        return True, "retrieval config valid"

    def research_registry() -> Tuple[bool, str]:
        from adverge.retrieval.source_registry import SourceRecord, SourceRegistry
        registry = SourceRegistry()
        registry.add(SourceRecord(id="doctor", title="doctor",
                                  url="https://example.org/doctor",
                                  retrieved_by="doctor", retrieved_at=0.0,
                                  verdict="ok", text="x"))
        return len(registry) == 1, "session registry accepts one record"

    def research_eval() -> Tuple[bool, str]:
        from adverge.retrieval.eval_rigor import recall_by_slice
        report = recall_by_slice(
            [{"id": "x", "system_slice": "doctor",
              "known_answer_identifiers": ["a"]}], ["a"])
        row = report.get("doctor") or {}
        return row.get("recall") == 1.0, "per-slice recall is measured"

    def research_compounding() -> Tuple[bool, str]:
        import tempfile
        from adverge.retrieval.compounding import MageroCycle
        # Degraded construction is the only mode the doctor can assert without
        # creating persistent state on the host; it must say informed, never gate.
        with tempfile.TemporaryDirectory() as folder:
            phase = MageroCycle(Path(folder) / "magero.json").current_phase()
        return phase == "informed", "degraded Magero is informed and non-gating"

    return [
        Invariant("INV-MODES", "Every ported mode is registered and no other", modes_exist),
        Invariant("INV-CONFIG", "Root config validates", config_valid),
        Invariant("INV-PURGE", "The agent pool has no removed agents",
                  no_forbidden_agents),
        Invariant("INV-LEDGER", "Ledger kinds map to canonical directories",
                  ledger_layout),
        Invariant("INV-RESEARCH-MODULES", "Research modules import",
                  research_modules),
        Invariant("INV-RESEARCH-CONFIG", "Retrieval config is valid",
                  research_config),
        Invariant("INV-RESEARCH-REGISTRY", "Session registry is usable",
                  research_registry),
        Invariant("INV-RESEARCH-EVAL", "Per-slice recall is measurable",
                  research_eval),
        Invariant("INV-RESEARCH-COMPOUND", "Degraded Magero does not gate",
                  research_compounding),
    ]