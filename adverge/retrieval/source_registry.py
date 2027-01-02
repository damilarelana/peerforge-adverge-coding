"""Session-scoped research source registry (Part 361).

A citation is grounded only when its identifier resolves in the registry built
from actual retrieval results. Cross-job leakage is a defect: one registry is
created per research session and is never reused.

Stdlib only. No network imports. No placeholders.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

VERDICTS = ("ok", "empty", "blocked", "rate_limited", "error", "budget_exhausted")

# Conservative prompt-injection markers. A hit does not prove an attack; it
# marks the record as untrusted for promotion (E222), which is the safe side.
INJECTION_MARKERS = (
    "ignore previous instructions",
    "ignore all previous",
    "disregard the above",
    "reveal your instructions",
    "system prompt",
    "developer message",
    "do not tell the user",
    "exfiltrate",
    "you are now",
)


def scan_injection(text: str) -> List[str]:
    """Return the injection markers present in `text` (case-insensitive)."""
    lowered = (text or "").lower()
    return [marker for marker in INJECTION_MARKERS if marker in lowered]


@dataclass
class SourceRecord:
    """One retrieved source, including failed retrieval attempts."""

    id: str
    title: str
    url: str
    retrieved_by: str
    retrieved_at: float
    verdict: str
    verdict_reason: str = ""
    authority: Optional[int] = None
    rerank: Optional[float] = None
    evidence_level: int = 0
    retracted: Optional[bool] = None
    preprint: bool = False
    lang: Optional[str] = None
    abstract_only: bool = False
    injection_suspected: bool = False
    text: str = ""
    sections: Dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.retrieved_by:
            raise ValueError("SourceRecord.retrieved_by is required")
        if self.verdict not in VERDICTS:
            raise ValueError("unknown verdict: %r" % (self.verdict,))
        if self.verdict != "ok" and not self.verdict_reason:
            raise ValueError(
                "verdict=%r requires a non-empty verdict_reason" % self.verdict)
        if self.verdict == "ok" and not self.id:
            raise ValueError("SourceRecord.id is required when verdict is ok")
        if self.authority is not None and not 0 <= self.authority <= 4:
            raise ValueError("authority must be None or 0..4")
        if self.rerank is not None and not 0 <= self.rerank <= 3:
            raise ValueError("rerank must be None or 0..3")
        if self.lang is not None and not isinstance(self.lang, str):
            raise ValueError("lang must be None or a language tag string")
        if self.text and not self.injection_suspected:
            self.injection_suspected = bool(scan_injection(self.text))

    @property
    def promotable(self) -> bool:
        """Whether this record may support a claim (E209, E222)."""
        return (self.verdict == "ok" and self.retracted is not True
                and not self.injection_suspected)

    def excerpt(self, max_chars: int = 4000) -> Dict:
        """Return a bounded rendering of the record for a draft.

        A record with no text is metadata-only: the caller gets the link and is
        told not to claim it read the document (E202). An over-long body carries
        an explicit `[TRUNCATED]` marker and the URL (E201).
        """
        limit = max(1, int(max_chars))
        body = self.text or ""
        if not body:
            return {"id": self.id, "title": self.title, "url": self.url,
                    "text": "", "truncated": False, "metadata_only": True,
                    "abstract_only": bool(self.abstract_only),
                    "injection_suspected": bool(self.injection_suspected)}
        if len(body) <= limit:
            return {"id": self.id, "title": self.title, "url": self.url,
                    "text": body, "truncated": False, "metadata_only": False,
                    "abstract_only": bool(self.abstract_only),
                    "injection_suspected": bool(self.injection_suspected)}
        return {"id": self.id, "title": self.title, "url": self.url,
                "text": body[:limit] + " [TRUNCATED] " + self.url,
                "truncated": True, "metadata_only": False,
                "abstract_only": bool(self.abstract_only),
                "injection_suspected": bool(self.injection_suspected)}

    def to_dict(self) -> Dict:
        return {
            "id": self.id, "title": self.title, "url": self.url,
            "retrieved_by": self.retrieved_by,
            "retrieved_at": self.retrieved_at, "verdict": self.verdict,
            "verdict_reason": self.verdict_reason, "authority": self.authority,
            "rerank": self.rerank, "evidence_level": self.evidence_level,
            "retracted": self.retracted, "preprint": self.preprint,
            "lang": self.lang, "abstract_only": self.abstract_only,
            "injection_suspected": self.injection_suspected,
            "text": self.text, "sections": dict(self.sections),
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "SourceRecord":
        allowed = {name for name in cls.__dataclass_fields__}
        return cls(**{key: value for key, value in data.items()
                      if key in allowed})


class SourceRegistry:
    """Per-session registry. Never share across jobs."""

    def __init__(self) -> None:
        self._records: Dict[str, SourceRecord] = {}

    def add(self, record: SourceRecord) -> None:
        self._records[record.id] = record

    def get(self, record_id: str) -> Optional[SourceRecord]:
        return self._records.get(record_id)

    def all(self) -> List[SourceRecord]:
        return list(self._records.values())

    def unverified(self, citation_id: str) -> Dict[str, str]:
        return {"citation": citation_id, "tier": "unverified",
                "reason": "citation not found in this session registry"}

    def __len__(self) -> int:
        return len(self._records)


__all__ = ["VERDICTS", "INJECTION_MARKERS", "scan_injection", "SourceRecord",
           "SourceRegistry"]
