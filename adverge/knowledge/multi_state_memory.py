"""Multi-state memory (Part 43, Part 72).

Entries move through candidate -> active -> retired. A transition is explicit
and recorded; an invalid transition is refused rather than silently applied, so
a retired entry cannot become active again without a new record.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

STATES = ("candidate", "active", "retired")
TRANSITIONS = {("candidate", "active"), ("candidate", "retired"),
               ("active", "retired")}


@dataclass
class Entry:
    id: str
    text: str
    state: str = "candidate"
    history: List[Dict[str, str]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.state not in STATES:
            raise ValueError("unknown state: %s" % self.state)
        self.history.append({"from": "", "to": self.state})

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "text": self.text, "state": self.state,
                "history": list(self.history)}


class MultiStateMemory:
    def __init__(self) -> None:
        self._entries: Dict[str, Entry] = {}

    def add(self, entry: Entry) -> Entry:
        if entry.id in self._entries:
            raise ValueError("entry already stored: %s" % entry.id)
        self._entries[entry.id] = entry
        return entry

    def transition(self, entry_id: str, target: str, *, reason: str = "") -> Entry:
        entry = self._entries.get(entry_id)
        if entry is None:
            raise KeyError("unknown entry: %s" % entry_id)
        if target not in STATES:
            raise ValueError("unknown state: %s" % target)
        if (entry.state, target) not in TRANSITIONS:
            raise ValueError("illegal transition %s -> %s" % (entry.state, target))
        entry.history.append({"from": entry.state, "to": target, "reason": reason})
        entry.state = target
        return entry

    def list(self, state: str | None = None) -> List[Dict[str, Any]]:
        rows = [entry.as_dict() for entry in self._entries.values()
                if state is None or entry.state == state]
        return sorted(rows, key=lambda row: row["id"])

    def counts(self) -> Dict[str, int]:
        out = {state: 0 for state in STATES}
        for entry in self._entries.values():
            out[entry.state] += 1
        return out
