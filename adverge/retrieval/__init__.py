"""Measured research capability (Part 361).

Self-contained retrieval, verification, eval-rigor, microarch, and compounding
primitives. No network is reached from package import; callers inject transport.
"""
from .augment import (BASE_WEIGHTS, ROUND3_AUGMENT, AugmentDecision,
                      NoViableSourceError, RetrievalResult, route)
from .cascade import CascadeResult, ResearchCascade
from .compounding import BlindSpotAtlas, MageroCycle, ResearchObservatory
from .eval_rigor import (build_report, continue_after_saturation, load_eval_set,
                         recall_by_slice, report_complete, target_met)
from .microarch_probe import measure_hot_path
from .session import SessionError, run_cascade, verify_claims
from .source_registry import (INJECTION_MARKERS, SourceRecord, SourceRegistry,
                              scan_injection)
from .verify_claim import Claim, Verification, falsify, judge, propose

__all__ = [
    "BASE_WEIGHTS", "ROUND3_AUGMENT", "AugmentDecision", "NoViableSourceError",
    "RetrievalResult", "route", "BlindSpotAtlas", "MageroCycle",
    "ResearchObservatory", "CascadeResult", "ResearchCascade",
    "load_eval_set", "recall_by_slice", "target_met", "build_report",
    "report_complete", "continue_after_saturation",    "measure_hot_path", "SourceRecord", "SourceRegistry", "Claim",
    "Verification", "falsify", "judge", "propose", "SessionError",
    "run_cascade", "verify_claims", "scan_injection", "INJECTION_MARKERS",
]
