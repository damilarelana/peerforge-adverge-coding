"""Decision backend interface (Part 34).

Every backend answers `decide(question)`. The interface check reports a backend
that cannot answer, instead of calling it and failing at the call site.
"""
from __future__ import annotations

from typing import Any, Dict, Protocol, runtime_checkable


@runtime_checkable
class Backend(Protocol):
    name: str

    def decide(self, question: Dict[str, Any]) -> Dict[str, Any]:
        ...


def check(backend: Any) -> Dict[str, Any]:
    problems = []
    if not getattr(backend, "name", ""):
        problems.append("missing name")
    if not callable(getattr(backend, "decide", None)):
        problems.append("missing decide()")
    return {"ok": not problems, "problems": problems}
