"""Source-weighted retrieval routing (Part 361).

The router is deterministic and fail-closed: if no source clears the minimum
weight it raises instead of returning an empty plan. `ROUND3_AUGMENT` maps each
canonical failure mode to lexical priors for the next GENERATE; it never mutates
the frozen AC engine.

Stdlib only. No placeholders.
"""
from __future__ import annotations

import re

from dataclasses import dataclass
from typing import Dict, List, Optional

BASE_WEIGHTS: Dict[str, float] = {
    "europe_pmc": 1.0,
    "pubmed": 1.0,
    "openalex": 0.6,
    "crossref": 0.2,
    "clinical_trials": 0.5,
    "openfda": 0.3,
    "deepseek_search": 1.0,
}

#: The sources that answer only a medical question. They are not selected by a
#: bare task context; medicine, trials and drug labels require medical evidence
#: in the question or an explicit source selection. This is the same rule the
#: research product applies in `source_router`, kept local because each
#: repository is self-contained.
MEDICAL_SOURCES = frozenset({"europe_pmc", "pubmed", "clinical_trials",
                             "openfda"})
_MEDICAL_QUESTION = re.compile(
    r"\b(patient|patients|clinical|trial|randomi[sz]ed|placebo|dose|dosing|"
    r"drug|pharmaco|therapy|treatment|disease|syndrome|cancer|tumou?r|"
    r"cardio|cardiovascular|diabet|obesity|semaglutide|metformin|statin|"
    r"vaccine|cohort|mortality|morbidity|efficacy|adverse|diagnos|"
    r"in\s+vivo|in\s+vitro|organoid|protein|enzyme|gene\s+expression)\b",
    re.I)
_MEDICAL_CATEGORIES = frozenset({"medical", "biomedical", "cardiology",
                                 "oncology", "pharma"})


def _medical_context(task_context: Dict) -> bool:
    """Does this task carry positive medical evidence or an explicit choice?"""
    context = task_context if isinstance(task_context, dict) else {}
    types = context.get("source_types") or []
    if isinstance(types, str):
        types = [types]
    if any(str(item) in MEDICAL_SOURCES or str(item) in (
            "biomedical", "clinical_trials", "regulatory") for item in types):
        return True
    if str(context.get("category") or "").lower() in _MEDICAL_CATEGORIES:
        return True
    question = str(context.get("question") or context.get("task") or "")
    return bool(_MEDICAL_QUESTION.search(question))

ROUND3_AUGMENT: Dict[str, List[str]] = {
    "refutation_empty": ["no effect", "failed to replicate", "non-significant"],
    "grounding_blocked": ["retraction", "erratum", "correction"],
    "budget_halted": [],
    "timeout": [],
    "corrupt_session": [],
    "locked": [],
    "blind_spot": ["no effect", "failed to replicate"],
    "no_viable_path": [],
    "target_unmet": ["upper_bound_violated", "holdout_loss_exceeded"],
}

FAILURE_MODES = tuple(ROUND3_AUGMENT)


class NoViableSourceError(RuntimeError):
    """No source weight clears the routing threshold."""


@dataclass(frozen=True)
class RetrievalResult:
    source: str
    weight: float
    snippet: str
    provenance_id: str
    budget_residual_usd: float
    target_metric_delta: Optional[float] = None


@dataclass(frozen=True)
class AugmentDecision:
    failure_mode: str
    priors: List[str]
    chosen_sources: List[str]
    expected_gain: float


def route(task_context: Dict, failure_mode: str,
          min_weight: float = 0.5) -> AugmentDecision:
    """Select sources and priors for the next GENERATE.

    `task_context` carries the question and any explicit source selection. A
    source below `min_weight` is not selected, and the medical family is
    withheld unless the context carries medical evidence or names it. An empty
    selection raises `NoViableSourceError`.
    """
    if failure_mode not in ROUND3_AUGMENT:
        raise ValueError("unknown failure_mode: %r" % (failure_mode,))
    priors = list(ROUND3_AUGMENT[failure_mode])
    medical = _medical_context(task_context)
    chosen = [source for source, weight in BASE_WEIGHTS.items()
              if weight >= min_weight
              and (medical or source not in MEDICAL_SOURCES)]
    if not chosen:
        raise NoViableSourceError(
            "route(): no source weight >= %.3f for %r"
            % (min_weight, failure_mode))
    return AugmentDecision(
        failure_mode=failure_mode,
        priors=priors,
        chosen_sources=chosen,
        expected_gain=sum(BASE_WEIGHTS[s] for s in chosen) / len(chosen),
    )


__all__ = [
    "BASE_WEIGHTS", "ROUND3_AUGMENT", "FAILURE_MODES",
    "NoViableSourceError", "RetrievalResult", "AugmentDecision", "route",
]
