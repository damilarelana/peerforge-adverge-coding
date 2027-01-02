"""External oracle checks (Part 30, Part 35).

An oracle is a named predicate with a source and a confidence. A verdict is only
returned when the oracle ran; an oracle that errors is `error`, which does not
count as agreement.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List


@dataclass
class Oracle:
    name: str
    predicate: Callable[[Any], bool]
    source: str

    def __post_init__(self) -> None:
        if not self.name.strip() or not self.source.strip():
            raise ValueError("an oracle needs a name and a source")
        if not callable(self.predicate):
            raise ValueError("predicate must be callable")


def ask(oracles: List[Oracle], artifact: Any) -> Dict[str, Any]:
    results = []
    for oracle in oracles:
        try:
            passed = bool(oracle.predicate(artifact))
            state = "pass" if passed else "fail"
            detail = ""
        except Exception as exc:
            state = "error"
            detail = "%s: %s" % (type(exc).__name__, exc)
        results.append({"oracle": oracle.name, "source": oracle.source,
                        "state": state, "detail": detail})
    failed = [row for row in results if row["state"] != "pass"]
    return {"oracles": len(results), "failed": failed, "ok": not failed,
            "results": results}
