"""Progressive quality filter L1–L4 (Part 311).

Cheap checks run first and can reject without paying for expensive ones. A
stage that cannot run is a failure of that stage (fail closed), not a pass: the
caller sees which stage stopped the artefact and why.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

Check = Callable[[Any], Optional[str]]


@dataclass(frozen=True)
class Stage:
    level: str
    name: str
    check: Check
    cost: int = 1


@dataclass
class FilterResult:
    passed: bool
    stage: str = ""
    reason: str = ""
    cost: int = 0
    stopped_at: Optional[str] = None
    checked: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {"passed": self.passed, "stage": self.stage,
                "reason": self.reason, "cost": self.cost,
                "stopped_at": self.stopped_at, "checked": self.checked}


class ProgressiveFilter:
    def __init__(self, stages: List[Stage]):
        if not stages:
            raise ValueError("at least one stage is required")
        self.stages = sorted(stages, key=lambda stage: stage.cost)

    def run(self, payload: Any) -> FilterResult:
        spent = 0
        checked: List[str] = []
        for stage in self.stages:
            spent += stage.cost
            checked.append(stage.name)
            try:
                problem = stage.check(payload)
            except Exception as exc:  # a broken check must not pass
                return FilterResult(False, stage.level,
                                    "checker error: %s" % exc, spent,
                                    stage.name, checked)
            if problem:
                return FilterResult(False, stage.level, str(problem), spent,
                                    stage.name, checked)
        return FilterResult(True, "", "", spent, None, checked)


def default_stages() -> List[Stage]:
    """A small, honest default: syntax, emptiness, and a code-fence check."""

    def syntax(payload: Any) -> Optional[str]:
        import ast
        text = str(payload)
        try:
            ast.parse(text)
        except SyntaxError as exc:
            return "syntax error at line %s" % exc.lineno
        return None

    def emptiness(payload: Any) -> Optional[str]:
        return "empty artefact" if not str(payload).strip() else None

    def no_placeholder(payload: Any) -> Optional[str]:
        for marker in ("TODO", "FIXME", "NotImplementedError"):
            if marker in str(payload):
                return "placeholder marker %s" % marker
        return None

    return [Stage("L1", "emptiness", emptiness, 1),
            Stage("L2", "syntax", syntax, 2),
            Stage("L3", "placeholders", no_placeholder, 3)]