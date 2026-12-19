"""Surface lock (Part 341, Part 349).

Verifies that only the declared surfaces are registered and no superseded one is
present. An undeclared surface is a lock violation, not an extra feature.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


def check(registered: Iterable[str], *, declared: Iterable[str]) -> Dict[str, Any]:
    present = sorted({str(item) for item in registered})
    allowed = {str(item) for item in declared}
    extra = [item for item in present if item not in allowed]
    missing = sorted(allowed - set(present))
    return {"registered": len(present), "extra": extra, "missing": missing,
            "ok": not extra}
