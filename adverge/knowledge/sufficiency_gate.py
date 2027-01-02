"""Sufficiency gate (Part 244).

Retrieval stops when the context can answer the query, not when the budget runs
out. Sufficiency is measured as query-term coverage over the retrieved passages;
when coverage is low the gate abstains instead of letting a drafting agent
invent the missing facts.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping

from adverge.decisions.primitives import DecisionKind, Verdict
from adverge.knowledge.reranker import tokenize


def coverage(query: str, passages: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    query_terms = set(tokenize(query))
    if not query_terms:
        return {"coverage": 0.0, "missing": [], "terms": 0}
    text = " ".join(str(row.get("text", "")) for row in passages)
    present = query_terms & set(tokenize(text))
    missing = sorted(query_terms - present)
    return {"coverage": round(len(present) / len(query_terms), 4),
            "missing": missing, "terms": len(query_terms)}


def gate(query: str, passages: Iterable[Mapping[str, Any]], *,
         min_coverage: float = 0.6, min_passages: int = 1) -> Verdict:
    rows = list(passages)
    report = coverage(query, rows)
    if not rows:
        return Verdict(DecisionKind.ABSTAIN, 0.0,
                       "no passages retrieved", "MEASURED")
    if len(rows) < min_passages:
        return Verdict(DecisionKind.ABSTAIN, 0.2,
                       "only %d passage(s), %d required"
                       % (len(rows), min_passages), "MEASURED")
    if report["coverage"] >= min_coverage:
        return Verdict(DecisionKind.ALLOW, min(1.0, report["coverage"]),
                       "coverage %.2f" % report["coverage"], "MEASURED")
    return Verdict(DecisionKind.DENY, report["coverage"],
                   "coverage %.2f < %.2f; missing: %s"
                   % (report["coverage"], min_coverage,
                      ", ".join(report["missing"][:8])), "MEASURED")


def need_more(report: Mapping[str, Any], *, min_coverage: float = 0.6) -> bool:
    return float(report.get("coverage", 0.0)) < min_coverage