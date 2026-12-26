"""Wiki maintenance (Part 120).

The maintainer decides which trace facts deserve a page: repeated failures with
the same signature, and a verified fix for one of them. It writes the page only
when the evidence count clears the threshold, and it records the trace ids that
justified it, so an uncited page cannot be created from a single event.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional

from adverge.knowledge.wiki import Page

MIN_EVIDENCE = 2


@dataclass
class Fact:
    signature: str
    kind: str
    trace_ids: List[str] = field(default_factory=list)
    fix: str = ""


def collect(traces: Iterable[Mapping[str, Any]], *,
            min_evidence: int = MIN_EVIDENCE) -> List[Dict[str, Any]]:
    grouped: Dict[str, Dict[str, Any]] = {}
    for trace in traces:
        signature = str(trace.get("signature", "")).strip()
        if not signature:
            continue
        row = grouped.setdefault(signature, {"signature": signature,
                                             "trace_ids": [],
                                             "kind": str(trace.get("kind", "trace")),
                                             "fix": ""})
        trace_id = str(trace.get("id", ""))
        if trace_id and trace_id not in row["trace_ids"]:
            row["trace_ids"].append(trace_id)
        if trace.get("fix"):
            row["fix"] = str(trace["fix"])
    return [row for row in grouped.values()
            if len(row["trace_ids"]) >= max(1, int(min_evidence))]


def build_page(signature: str, *, trace_ids: List[str], fix: str = "",
               title: Optional[str] = None) -> Page:
    if not trace_ids:
        raise ValueError("a page needs at least one trace id")
    slug = "".join(character if character.isalnum() else "-"
                   for character in signature.lower()).strip("-")[:60]
    if not slug:
        raise ValueError("signature produces an empty slug")
    body_lines = ["Observed failure signature: `%s`." % signature, ""]
    if fix:
        body_lines += ["Fix: %s" % fix]
    return Page(slug=slug, title=title or signature,
                body="\n".join(body_lines).strip(),
                citations=["trace:%s" % trace_id for trace_id in trace_ids])


def maintain(traces: Iterable[Mapping[str, Any]], *,
             min_evidence: int = MIN_EVIDENCE) -> Dict[str, Any]:
    facts = collect(traces, min_evidence=min_evidence)
    pages = []
    for fact in facts:
        pages.append(build_page(fact["signature"], trace_ids=fact["trace_ids"],
                                fix=fact["fix"]))
    return {"facts": len(facts), "pages": [page.as_dict() for page in pages],
            "written": len(pages)}
