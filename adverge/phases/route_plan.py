# adverge/phases/route_plan.py
"""The task route (applicability plan): what kind of task is this, which of
*this product's* sources apply, and which workflow stages should run?

This is not a network route and nothing leaves the repository. It is a local
applicability record: a prompt is mapped to the declared source table and to the
work-pattern stages, before the run spends anything.

The deterministic preflight in ``task_kind.py`` answers one question: does the
prompt belong to this product's domain? That is necessary but not sufficient.
A run also needs to know *what kind* of task it is and *which of this product's
sources* are applicable. Without that, a product applies its whole source
catalogue to every prompt — the failure mode where an unrelated question is
answered from the wrong literature.

This module writes that answer as one reviewable record **before** the run
spends anything:

    {"domain", "in_domain", "intent", "work_kind", "pattern",
     "sources": [id...], "stages": [{id,label}...], "note"}

Three rules keep it honest:

* it calls no model; every field is a count, a declared keyword match or a
  pattern id from the existing catalogue, so the same prompt always yields the
  same route;
* outside the product's declared domain it returns **no sources** and says so.
  The generic workflow stages remain (a chain can still draft an answer), but
  the product does not pretend its own source set is the right one;
* it does not refuse anything. Refusal is ``task_kind.preflight``'s decision
  and stays a config choice; this record is advisory evidence.

Products declare their source table below. A source that is not declared is not
in the route.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Sequence

PRODUCT = "coding"

#: Each declared source: the id, when it applies, and whether it is freely
#: accessible. `intents` uses the closed vocabulary below; "*" means any intent.
SOURCES: Sequence[Mapping[str, Any]] = (
    {"id": "repository", "label": "This repository's source tree", "intents": "*", "free": True},
    {"id": "tests", "label": "The test suite and its fixtures", "intents": ("code", "review"), "free": True},
    {"id": "documentation", "label": "Repository docs and the user guide", "intents": ("definition", "howto", "explanation", "review"), "free": True},
    {"id": "issue_tracker", "label": "Recorded issues and task files", "intents": ("planning", "review", "code"), "free": True},
    {"id": "package_registry", "label": "Declared dependencies and their licences", "intents": ("code", "review"), "free": True},
)

INTENTS = ("factoid", "comparison", "definition", "howto", "explanation",
           "list", "opinion", "creative", "calculation", "code", "review",
           "planning", "outreach", "application", "study", "search")

_INTENT_SIGNALS = (
    ("comparison", r"\b(vs\.?|versus|compare|difference between|better than)\b"),
    ("definition", r"^(what is|what are|define|meaning of|definition of)\b"),
    ("howto", r"^(how (do|does|to|can)|steps to|guide to)\b"),
    ("calculation", r"\b(calculate|compute|how many|how much|convert)\b"),
    ("code", r"\b(code|function|implement|debug|stack trace|refactor|api|fix|bug|failing)\b"),
    ("review", r"\b(literature review|systematic review|meta-?analysis|state of the art|survey|critique)\b"),
    ("list", r"^(list|name|give me \d+|top \d+|examples of)\b"),
    ("opinion", r"\b(should i|is it better|do you think|recommend)\b"),
    ("creative", r"\b(write a|story|poem|screenplay|imagine|premise)\b"),
    ("search", r"\b(find|search|discover|look for|hunt for)\b"),
    ("outreach", r"\b(email|outreach|contact|message|introduce myself|cover letter)\b"),
    ("application", r"\b(application|apply|statement|proposal|cv|resume|personal statement)\b"),
    ("planning", r"\b(plan|schedule|roadmap|timeline|prepare|strategy)\b"),
    ("study", r"\b(revise|revision|study|exam|quiz|flashcard|practice)\b"),
    ("factoid", r"^(who|when|where|which|whose|whom)\b"),
)


def classify_intent(text: Any) -> str:
    """One bounded intent word, or ``explanation`` when no signal is present."""
    value = str(text or "").lower()
    for name, pattern in _INTENT_SIGNALS:
        if re.search(pattern, value):
            return name
    return "explanation"


def _declared(task_description: Any, config: Any = None) -> Dict[str, Any]:
    from . import task_kind
    return task_kind.classify(task_description, config if config is not None
                              else load_config())


def load_config() -> Dict[str, Any]:
    """This repository's declared config, read once per call.

    The route is advisory; a config that cannot be read must not crash a run.
    An unreadable config yields an empty mapping, so the route says "unknown"
    rather than inventing a domain.
    """
    import json
    import pathlib
    path = pathlib.Path(__file__).resolve().parents[1] / "config.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _sources(intent: str, in_domain: bool) -> List[Dict[str, Any]]:
    if not in_domain:
        return []
    rows: List[Dict[str, Any]] = []
    for row in SOURCES:
        intents = row.get("intents") or ()
        if intents == "*" or intent in intents or not intents:
            rows.append(dict(row))
    return rows


def _stages(text: Any) -> List[Dict[str, str]]:
    """The work pattern's steps, in order. A catalogue fault is an empty list."""
    try:
        from adverge.orchestration import patterns
        work = patterns.classify_work(text)
        shape = patterns.pattern(work.get("pattern") or work.get("kind"))
        return [{"id": step.id, "label": step.name,
                 "mode": getattr(step, "kind", "")} for step in shape.steps]
    except Exception:  # noqa: BLE001 - a route is evidence, never a gate
        return []


def plan(task_description: Any, config: Any = None,
         intent_hint: str = "", subject_hint: str = "") -> Dict[str, Any]:
    """The route record for one prompt. Pure and total.

    ``intent_hint`` and ``subject_hint`` are the classifier's reading. They may
    narrow the sources and stages; they never change the product-domain verdict
    (``in_domain``/``out_of_domain``), which stays the deterministic floor.
    """
    declared = _declared(task_description, config)
    domain = str(declared.get("domain") or "")
    kind = str(declared.get("kind") or "unknown")
    in_domain = bool(domain) and domain != "unknown" and kind == domain
    out_of_domain = kind == "out_of_domain"
    intent = (intent_hint if intent_hint in INTENTS
              else classify_intent(task_description))
    try:
        from adverge.orchestration import patterns
        work = patterns.classify_work(task_description)
    except Exception:  # noqa: BLE001
        work = {"kind": "general", "pattern": "general", "confidence": 0.0}
    sources = _sources(intent, in_domain)
    stages = _stages(task_description)
    if out_of_domain:
        note = ("This prompt is outside %s's declared domain; no declared source "
                "is applicable. The answer must name that mismatch rather than "
                "dress another domain's sources as evidence." % (PRODUCT,))
    elif not in_domain:
        note = ("The prompt did not match a declared in-domain keyword; sources "
                "are withheld until it does. Nothing is inferred from silence." )
    elif not sources:
        note = "No declared source matches this intent; the run records that fact."
    else:
        note = ("%d declared source(s) apply to a %s task in %s."
                % (len(sources), intent, PRODUCT))
    return {
        "domain": domain,
        "product": PRODUCT,
        "kind": kind,
        "in_domain": in_domain,
        "out_of_domain": out_of_domain,
        "confidence": declared.get("confidence") or "low",
        "matched": list(declared.get("matched") or []),
        "intent": intent,
        "subject": str(subject_hint or "general")[:40],
        "work_kind": work.get("kind"),
        "pattern": work.get("pattern"),
        "pattern_confidence": work.get("confidence"),
        "sources": [str(row.get("id")) for row in sources],
        "source_detail": sources,
        "stages": stages,
        "note": note,
    }


__all__ = ["PRODUCT", "SOURCES", "INTENTS", "classify_intent", "load_config",
           "plan"]
