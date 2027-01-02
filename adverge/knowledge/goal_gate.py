"""Goal-based evaluation gate (Part 43, EVAL-1..3).

A goal gate runs an explicit check after a draft. There are three honest
outcomes: the check passed, it failed within its attempt budget, or there is no
check to run (abstain). A missing gate command is never treated as a pass.
"""
from __future__ import annotations

import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from adverge.decisions.primitives import DecisionKind, Verdict

Runner = Callable[[str], bool]


@dataclass
class GoalGate:
    goal: str
    gate_command: str = ""
    max_attempts: int = 3
    retry_on_failure: bool = True
    runner: Optional[Runner] = None
    timeout: int = 60

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if not self.goal.strip():
            raise ValueError("goal is required")

    def evaluate(self, workdir: Path | str = ".") -> Dict[str, Any]:
        if self.runner is None and not self.gate_command.strip():
            return {"verdict": Verdict(DecisionKind.ABSTAIN, 0.0,
                                      "no gate configured", "MEASURED").as_dict(),
                    "attempts": 0, "observed": False}
        attempts: List[Dict[str, Any]] = []
        limit = self.max_attempts if self.retry_on_failure else 1
        for attempt in range(1, limit + 1):
            passed, detail = self._run_once(workdir)
            attempts.append({"attempt": attempt, "passed": passed,
                             "detail": detail})
            if passed:
                return {"verdict": Verdict(DecisionKind.ALLOW, 1.0,
                                          "goal met on attempt %d" % attempt,
                                          "MEASURED").as_dict(),
                        "attempts": attempt, "history": attempts,
                        "observed": True}
        return {"verdict": Verdict(DecisionKind.DENY, 0.0,
                                  "goal not met after %d attempt(s)" % limit,
                                  "MEASURED").as_dict(),
                "attempts": limit, "history": attempts, "observed": True}

    def _run_once(self, workdir: Path | str) -> tuple[bool, str]:
        if self.runner is not None:
            try:
                return bool(self.runner(self.goal)), "runner"
            except Exception as exc:
                return False, "%s: %s" % (type(exc).__name__, exc)
        try:
            argv = shlex.split(self.gate_command)
            proc = subprocess.run(argv, cwd=str(workdir), capture_output=True,
                                  text=True, timeout=self.timeout)
            return proc.returncode == 0, "exit %s" % proc.returncode
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            return False, "%s: %s" % (type(exc).__name__, exc)


def evaluate_goal(goal: str, predicate: Callable[[], bool]) -> Verdict:
    """Convenience wrapper for a pure predicate."""
    try:
        return (Verdict(DecisionKind.ALLOW, 1.0, "goal met", "MEASURED")
                if predicate() else
                Verdict(DecisionKind.DENY, 0.0, "goal not met", "MEASURED"))
    except Exception as exc:
        return Verdict(DecisionKind.ABSTAIN, 0.0, "predicate error: %s" % exc)