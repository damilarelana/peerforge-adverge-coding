"""Single routing override (Part 125).

One harness, one provider, one model, with a reason and an author. The override
is validated against the provider catalogue; an unknown provider is refused
rather than silently falling back to the default.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, Mapping, Set


@dataclass(frozen=True)
class Override:
    harness: str
    provider: str
    model: str = ""
    reason: str = ""

    def __post_init__(self) -> None:
        if not self.harness.strip() or not self.provider.strip():
            raise ValueError("harness and provider are required")

    def as_dict(self) -> Dict[str, Any]:
        return {"harness": self.harness, "provider": self.provider,
                "model": self.model, "reason": self.reason}


def apply(overrides: Iterable[Override], providers: Set[str]) -> Dict[str, Any]:
    rows = {}
    problems = []
    for override in overrides:
        if override.provider not in providers:
            problems.append({"harness": override.harness,
                             "problem": "unknown provider %r" % override.provider})
            continue
        if override.harness in rows:
            problems.append({"harness": override.harness,
                             "problem": "duplicate override"})
            continue
        rows[override.harness] = override.as_dict()
    return {"overrides": rows, "problems": problems, "ok": not problems}
