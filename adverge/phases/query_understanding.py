# adverge/phases/query_understanding.py
"""What kind of task is this, in which subject, and which sources apply?

The deterministic preflight in ``task_kind.py`` and the source/stage record in
``route_plan.py`` answer part of the question. This module adds the part that
needs a model: the **subject** of the task (medicine, software, animation,
control theory, …) and its **intent** (comparison, how-to, review, code, …).

It is a local, bounded classifier in front of the workflow:

* the deterministic keyword floor is always the fallback and the floor;
* the ranked local decision chain (``decision_models``) may refine the subject
  and intent; an answer is accepted only when it passes the closed schema;
* the binary ``d1-2B`` model answers "is this about medicine or biology?" with a
  calibrated label. It records ``subject_medical``; it does not rewrite the
  task's domain on its own;
* a **search brief** records the intent, entities and one optimised query, so
  the first phase sees the subject rather than the request's framing.

The result is advisory and never refuses a run. It is stored on the run and
returned by ``run_pipeline`` under ``query_understanding``.

Why this exists in every product: a coding prompt can be about a medical-device
animation, a supervisor prompt can be about a biomedical lab, a job prompt can
be about a medical-device company, and a study prompt can be about medicine.
Without this step the workflow's terminology, source choice and stage hints
would be blind to the subject.
"""
from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Dict, List, Mapping, Optional, Sequence

from . import route_plan
from .decision_models import INTENTS, classify as classify_task, probe_medical

DEFAULT_DOMAINS = ("general", "software", "media", "data", "infrastructure",
                   "biomedical", "humanities", "business", "legal")
DEFAULT_MEDICAL = ("biomedical", "medicine")
_FRAME = re.compile(
    r"^(please\s+)?(can you\s+)?(give me\s+)?(a\s+|an\s+|the\s+)?"
    r"(brief\s+|short\s+|detailed\s+)?(summary|overview|explanation|"
    r"description|account|analysis|answer)\s+(of|about|on|for)?\s*(the\s+)?",
    re.I)
_STOP = frozenset("""
a an and are as at be but by can could did do does for from has have how i if in
into is it its me my no not of on or our please should so than that the their
them then there these they this those to too us was we were what when where
which who whom why will with would you your
""".split())


def _text(value: Any, limit: int = 4000) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


def _block(config: Optional[Mapping[str, Any]]) -> Mapping[str, Any]:
    if not isinstance(config, Mapping):
        return {}
    value = config.get("query_understanding")
    return value if isinstance(value, Mapping) else {}


def _domains(block: Mapping[str, Any]) -> List[str]:
    raw = block.get("domains")
    if isinstance(raw, list) and raw:
        return [str(item).strip() for item in raw if str(item).strip()]
    return list(DEFAULT_DOMAINS)


def _subject_by_keywords(text: str, block: Mapping[str, Any]) -> str:
    rules = block.get("subject_keywords")
    if not isinstance(rules, Mapping):
        return "general"
    lowered = str(text or "").lower()
    for domain, words in rules.items():
        if not isinstance(words, (list, tuple)):
            continue
        for word in words:
            token = str(word or "").strip().lower()
            if not token:
                continue
            # Short tokens (ai, art, law, code, ui) must match whole words so
            # "air" is not ai and "article" is not art. Longer keywords keep
            # prefix matching for deliberate stems such as "diagnos"/"infra".
            suffix = r"(?:s|es)?\b" if len(token) <= 4 else ""
            if re.search(r"\b" + re.escape(token) + suffix, lowered):
                return str(domain)
    return "general"


def _entities(text: str) -> List[str]:
    found: List[str] = []
    for match in re.finditer(r"\b([A-Z][A-Za-z0-9'’-]+(?:\s+[A-Z][A-Za-z0-9'’-]+)*)",
                             str(text or "")):
        value = match.group(1).strip()
        if value.lower() in _STOP or len(value) < 2:
            continue
        if value.lower() not in {x.lower() for x in found}:
            found.append(value)
    return found[:8]


#: Wording that names the executor without a model. It is a *floor*: the wording
#: decides when it is explicit, and the model is the tie-break only when silent.
_EXECUTOR_SIGNALS = (
    ("simulation", re.compile(
        r"\b(simulate|simulation|numerical(ly)? (solve|integrat)|"
        r"solve the (ode|pde|equation)|trajectory|"
        r"reproduce (the|these) (measurement|data|observ)|"
        r"fit (a|the) model (to|on) (the|this) data|"
        r"infer the (law|equations?|dynamics))\b", re.I)),
    ("code", re.compile(
        r"\b(write|implement|refactor|debug|add)\b[\w\s]{0,30}?"
        r"\b(function|script|program|parser|class|module|test|endpoint|cli)\b|"
        r"\bunit tests?\b|\bstack trace\b", re.I)),
    ("writing", re.compile(
        r"\b(write|draft|edit|rewrite) (an? )?(essay|post|blog|article|"
        r"letter|proposal|paragraph|chapter)\b|\bfrom my notes\b", re.I)),
)


def _executor_by_keywords(question: str) -> str:
    """The executor the wording names, or ``research`` (the default)."""
    text = str(question or "")
    for name, pattern in _EXECUTOR_SIGNALS:
        if pattern.search(text):
            return name
    return "research"


def _focus(text: str) -> List[str]:
    out: List[str] = []
    for word in re.findall(r"[a-z][a-z0-9'-]{2,}", str(text or "").lower()):
        if word in _STOP or word in out:
            continue
        out.append(word)
    return out[:12]


def _search_query(text: str) -> str:
    stripped = _FRAME.sub("", str(text or "")).strip(" ?.")
    return (stripped if len(stripped) >= 4 else str(text or ""))[:240]


def _brief(question: str, subject: str, intent: str,
           sources: Sequence[str], executor: str = "research",
           coverage: str = "focused",
           ambiguous: bool = False) -> Dict[str, Any]:
    return {
        "question": _text(question, 400),
        "intent": intent,
        "subject": subject,
        "executor": executor,
        "coverage": coverage,
        "ambiguous": bool(ambiguous),
        "entities": _entities(question),
        "focus_terms": _focus(question),
        "search_query": _search_query(question),
        "sources": list(sources),
        "note": "The brief is what the classifier understood; it is a plan, not evidence.",
    }


def _ask_local(question: str, block: Mapping[str, Any],
               domains: Sequence[str],
               config: Optional[Mapping[str, Any]] = None,
               session_config: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    result = classify_task(question, block, domains, config=config,
                           session_config=session_config)
    answer = result.get("answer")
    attempts = result.get("attempts") or []
    decision = {
        "model": result.get("model") or "",
        "provider": result.get("provider") or "",
        "attempts": attempts,
        "harness": "workflow" if any(
            row.get("harness") == "workflow" and row.get("status") == "ok"
            for row in attempts) else "local",
        "fallback_used": any(row.get("status") != "ok" for row in attempts),
    }
    if not answer:
        return {"answer": None, "decision": decision}
    answer = dict(answer)
    answer["decision"] = decision
    return {"answer": answer, "decision": decision}


def understand(task_description: str,
               config: Optional[Mapping[str, Any]] = None,
               session_config: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """Return the task understanding. Never raises."""
    question = _text(task_description)
    block = _block(config)
    domains = _domains(block)
    plan = route_plan.plan(question, config)
    subject = _subject_by_keywords(question, block)
    intent = str(plan.get("intent") or "explanation")
    decision: Dict[str, Any] = {}
    probe: Dict[str, Any] = {}
    answered: Optional[Mapping[str, Any]] = None
    models_on = os.environ.get("PEERFORGE_QUERY_UNDERSTANDING",
                               "on").strip().lower() not in (
                                   "off", "0", "false", "no")
    if bool(block.get("enabled", True)) and models_on:
        try:
            if session_config is None:
                decision = _ask_local(question, block, domains, config=config)
            else:
                decision = _ask_local(question, block, domains, config=config,
                                      session_config=session_config)
            answered = decision.get("answer")
        except Exception:  # noqa: BLE001 - the floor remains
            decision, answered = {}, None
        try:
            probe = probe_medical(question, block)
        except Exception:  # noqa: BLE001 - a probe is evidence, not a gate
            probe = {}
    subject_source = "keyword" if subject != "general" else "floor"
    intent_source = "keyword" if intent != "explanation" else "floor"
    if answered:
        candidate = str(answered.get("domain") or "")
        # The deterministic subject is a floor: a model may name a subject the
        # keywords missed, but it does not overrule a positive keyword signal
        # ("medical device animation" stays biomedical even if a small model
        # calls it design).
        if candidate in domains and subject == "general":
            subject = candidate
            subject_source = "model"
        candidate_intent = str(answered.get("intent") or "")
        if candidate_intent in INTENTS and intent == "explanation":
            intent = candidate_intent
            intent_source = "model"
    medical_domains = block.get("medical_domains")
    medical_domains = tuple(medical_domains) if isinstance(
        medical_domains, (list, tuple)) and medical_domains else DEFAULT_MEDICAL
    probe_yes = (probe.get("answer") == "yes"
                 and float(probe.get("confidence") or 0) >= 0.8)
    subject_medical = subject in medical_domains or probe_yes
    # Recompute sources/stages against the understood intent, so the model's
    # reading changes the route rather than only the label.
    plan = route_plan.plan(question, config, intent_hint=intent,
                           subject_hint=subject)
    sources = list(plan.get("sources") or [])
    # The executor: wording first, then the model, then the default. A small
    # model that called "simulate the damped wave" `code` must not decide.
    floor_executor = _executor_by_keywords(question)
    model_executor = str((answered or {}).get("executor") or "").strip().lower()
    if model_executor not in ("research", "simulation", "code", "writing"):
        model_executor = "research"
    # A model's "writing" must agree with the intent it also returned; prose is
    # not the executor for an explanation or a calculation.
    if model_executor == "writing" and intent not in (
            "creative", "outreach", "application", "study"):
        model_executor = "research"
    if floor_executor != "research":
        executor, executor_source = floor_executor, "keyword"
    elif model_executor != "research":
        executor, executor_source = model_executor, "model"
    else:
        executor, executor_source = "research", "floor"
    return {
        "schema_version": 1,
        "question": question,
        "product": plan.get("product"),
        "domain": plan.get("domain"),
        "subject": subject,
        "subject_source": subject_source,
        "subject_medical": bool(subject_medical),
        "intent": intent,
        "intent_source": intent_source,
        "coverage": (answered or {}).get("coverage") or "focused",
        "ambiguous": bool((answered or {}).get("ambiguous")),
        "confidence": (answered or {}).get("confidence", 0.0),
        "senses": (answered or {}).get("senses") or [],
        "sources": sources,
        "stages": list(plan.get("stages") or []),
        "in_domain": bool(plan.get("in_domain")),
        "out_of_domain": bool(plan.get("out_of_domain")),
        "executor": executor,
        "executor_source": executor_source,
        "brief": _brief(question, subject, intent, sources, executor,
                        str((answered or {}).get("coverage") or "focused"),
                        bool((answered or {}).get("ambiguous"))),
        "decision": (decision or {}).get("decision") or {},
        "medical_probe": probe,
        "method": "decision_model" if answered else "keyword",
        "note": plan.get("note") or "",
        "at": time.time(),
    }


__all__ = ["DEFAULT_DOMAINS", "understand"]


def _dump(payload: Mapping[str, Any]) -> str:
    """A small helper for a caller that wants the record as one line."""
    return json.dumps(dict(payload), sort_keys=True)
