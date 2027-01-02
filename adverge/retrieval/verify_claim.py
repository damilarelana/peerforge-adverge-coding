"""Adversarial claim verification (Part 361).

Proposer -> Falsifier -> Judge. The Falsifier receives no Judge verdict; the
Judge must be a different agent from the Proposer. A citation absent from the
session registry is `unverified`/`refuted`, never `grounded`.

Stdlib only. No placeholders.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Dict, List

from .source_registry import SourceRegistry

REFUTATION_STATES = ("not_run", "running", "survived", "refuted", "done_no_contrary")
VERDICTS = ("survived", "refuted", "pending")


@dataclass
class Claim:
    sentence: int
    claim: str
    source: str
    section: str
    span: tuple
    support: str
    refutation: str = "not_run"


@dataclass
class Verification:
    claim: Claim
    probes: List[Dict] = field(default_factory=list)
    verdict: str = "pending"
    judge_agent: str = ""
    proposer_agent: str = ""
    unverified_reason: str = ""


def propose(question: str, registry: SourceRegistry, proposer_agent: str,
            claim_text: str, citation_id: str, sentence: int = 0) -> Verification:
    """Create a claim bound to a registry record."""
    record = registry.get(citation_id)
    if record is None:
        return Verification(
            claim=Claim(sentence=sentence, claim=claim_text, source=citation_id,
                        section="", span=(0, 0), support="unsupported",
                        refutation="not_run"),
            verdict="refuted",
            proposer_agent=proposer_agent,
            unverified_reason="citation not found in this session registry",
        )
    section = next(iter(record.sections), "body") if record.sections else "body"
    return Verification(
        claim=Claim(sentence=sentence, claim=claim_text, source=citation_id,
                    section=section, span=(0, len(record.text or "")),
                    support="entailed", refutation="not_run"),
        proposer_agent=proposer_agent,
    )


def falsify(verification: Verification, refutation_queries: List[str],
            falsifier_agent: str) -> Verification:
    """Record targeted counter-queries without seeing a Judge verdict."""
    verification.probes = [
        {"query": query, "agent": falsifier_agent, "issued_at": time.time()}
        for query in refutation_queries
    ]
    verification.claim.refutation = "running"
    return verification


def judge(verification: Verification, probe_results: List[Dict],
          judge_agent: str, proposer_agent: str) -> Verification:
    """Resolve the claim from probe results; Judge must differ from Proposer."""
    if judge_agent == proposer_agent:
        raise ValueError("judge must be a distinct agent from proposer")
    contradicts = any(bool(result.get("contradicts")) for result in probe_results)
    verification.claim.refutation = "refuted" if contradicts else "done_no_contrary"
    verification.verdict = "refuted" if contradicts else "survived"
    verification.judge_agent = judge_agent
    return verification


__all__ = ["REFUTATION_STATES", "VERDICTS", "Claim", "Verification",
           "propose", "falsify", "judge"]
