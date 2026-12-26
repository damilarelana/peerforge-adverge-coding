"""RSI grading (Part 141).

Grades a proposal against acceptance criteria: pass only when every criterion is
observed and true. A missing criterion is `unmeasured`, never a pass.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def grade(criteria: Iterable[str], results: Mapping[str, bool]) -> Dict[str, Any]:
    required = [str(item) for item in criteria if str(item).strip()]
    missing = [item for item in required if item not in results]
    failed = [item for item in required if results.get(item) is False]
    return {"criteria": len(required), "missing": missing, "failed": failed,
            "verdict": "unmeasured" if missing else "fail" if failed else "pass"}
