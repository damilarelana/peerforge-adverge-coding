"""Four-stage research retrieval cascade (Part 361).

The cascade is the only entry point for a research sub-query. It is
cheapest-first: memory -> identifier/URL fetch -> scholarly connectors -> web
search. Stage 4 fires only when every Stage-3 adapter returned no results or
failed; a Stage-3 partial success stops at Stage 3 and records the failure.

Adapters are injected callables so tests and offline builds never reach the
network implicitly. Stdlib only. No placeholders.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, Iterable, List, Optional, Sequence

from .source_registry import SourceRecord

MemoryLookup = Callable[[str], Sequence[SourceRecord]]
IdentifierLookup = Callable[[str, Sequence[str]], Sequence[SourceRecord]]
Connector = Callable[[str], Sequence[SourceRecord]]
WebSearch = Callable[[str], Sequence[SourceRecord]]

STAGES = ("memory", "url_fetch", "scholarly", "web_search", "all_sources_failed")


@dataclass
class CascadeResult:
    query: str
    stage: str
    records: List[SourceRecord] = field(default_factory=list)
    partial: bool = False
    failing_adapters: List[str] = field(default_factory=list)
    searched: List[str] = field(default_factory=list)
    reason: str = ""

    @property
    def ok(self) -> bool:
        return bool(self.records) and self.stage != "all_sources_failed"

    def to_dict(self) -> Dict:
        return {
            "query": self.query,
            "stage": self.stage,
            "records": [record.id for record in self.records],
            "partial": self.partial,
            "failing_adapters": list(self.failing_adapters),
            "searched": list(self.searched),
            "reason": self.reason,
            "ok": self.ok,
        }


def _usable(records: Iterable[SourceRecord]) -> List[SourceRecord]:
    return [record for record in records if record.verdict == "ok"]


class ResearchCascade:
    def __init__(self, memory: Optional[MemoryLookup] = None,
                 identifier: Optional[IdentifierLookup] = None,
                 scholarly: Optional[Dict[str, Connector]] = None,
                 web: Optional[WebSearch] = None):
        self.memory = memory
        self.identifier = identifier
        self.scholarly = dict(scholarly or {})
        self.web = web

    def retrieve(self, query: str,
                 identifiers: Optional[Sequence[str]] = None) -> CascadeResult:
        query = str(query).strip()
        if not query:
            return CascadeResult("", "all_sources_failed",
                                 reason="no_query: empty query never reaches a source")

        if self.memory is not None:
            records = [record for record in self.memory(query)
                       if record.verdict == "ok" and len(record.text or "") >= 200]
            if records:
                return CascadeResult(query, "memory", records)

        if identifiers and self.identifier is not None:
            records = _usable(self.identifier(query, list(identifiers)))
            if records:
                return CascadeResult(query, "url_fetch", records)

        searched: List[str] = []
        failed: List[str] = []
        if self.scholarly:
            records: List[SourceRecord] = []
            for name in sorted(self.scholarly):
                searched.append(name)
                try:
                    found = _usable(self.scholarly[name](query))
                except Exception:
                    failed.append(name)
                    continue
                if found:
                    records.extend(found)
            if records:
                return CascadeResult(query, "scholarly", records,
                                     partial=bool(failed),
                                     failing_adapters=list(failed),
                                     searched=searched,
                                     reason=("partial adapter failure"
                                             if failed else ""))

        if self.web is not None:
            searched.append("web_search")
            try:
                records = _usable(self.web(query))
            except Exception as exc:
                return CascadeResult(query, "all_sources_failed", searched=searched,
                                     failing_adapters=list(failed),
                                     reason="web search failed: %s" % exc)
            if records:
                return CascadeResult(query, "web_search", records,
                                     searched=searched,
                                     failing_adapters=list(failed))
            return CascadeResult(
                query, "all_sources_failed", searched=searched,
                failing_adapters=list(failed),
                reason=("no_results: every searched source returned zero records"
                        if not failed else
                        "all_adapters_failed: %s" % ", ".join(failed)))

        if searched:
            return CascadeResult(
                query, "all_sources_failed", searched=searched,
                failing_adapters=list(failed),
                reason=("no_results: every searched source returned zero records"
                        if not failed else
                        "all_adapters_failed: %s" % ", ".join(failed)))
        return CascadeResult(query, "all_sources_failed",
                             reason="no source adapter produced a result")


__all__ = ["STAGES", "CascadeResult", "ResearchCascade"]
