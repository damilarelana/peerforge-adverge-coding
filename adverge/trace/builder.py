"""Trace builder (Part 66).

A trace is a projection of the event stream: consecutive events for the same
node become one span with a start and end sequence. Building is pure; the
builder never appends to the log it reads.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping


@dataclass
class Span:
    node: str
    events: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def start_seq(self) -> int:
        return int(self.events[0].get("seq", 0)) if self.events else 0

    @property
    def end_seq(self) -> int:
        return int(self.events[-1].get("seq", 0)) if self.events else 0

    @property
    def kind(self) -> str:
        return str(self.events[0].get("type", "")) if self.events else ""

    def as_dict(self) -> Dict[str, Any]:
        return {"node": self.node, "kind": self.kind,
                "start_seq": self.start_seq, "end_seq": self.end_seq,
                "events": len(self.events)}


@dataclass
class Trace:
    spans: List[Span] = field(default_factory=list)
    events: int = 0

    def summary(self) -> Dict[str, Any]:
        by_kind: Dict[str, int] = {}
        for span in self.spans:
            by_kind[span.kind] = by_kind.get(span.kind, 0) + 1
        return {"events": self.events, "spans": len(self.spans),
                "nodes": sorted({span.node for span in self.spans}),
                "by_kind": dict(sorted(by_kind.items()))}

    def to_dict(self) -> Dict[str, Any]:
        return {"summary": self.summary(),
                "spans": [span.as_dict() for span in self.spans]}


def build(events: Iterable[Mapping[str, Any]]) -> Trace:
    rows = [dict(event) for event in events]
    spans: List[Span] = []
    for event in rows:
        node = str(event.get("node", event.get("type", "event")))
        if spans and spans[-1].node == node:
            spans[-1].events.append(event)
        else:
            spans.append(Span(node=node, events=[event]))
    return Trace(spans=spans, events=len(rows))


def from_file(path) -> Trace:
    import json
    from pathlib import Path

    target = Path(path)
    if not target.exists():
        return build([])
    events = []
    for line in target.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                events.append(json.loads(line))
            except ValueError:
                continue
    return build(events)