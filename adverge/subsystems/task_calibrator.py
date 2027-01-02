"""Task calibration (Part 12.41, Part 34).

Chooses a starting mode from measurable signals in the task text: length,
breadth (files or components named), risk words, and test expectations. The
choice is a suggestion with its reasons attached; nothing is hidden.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List

FILE = re.compile(r"\b[\w./-]+\.(?:py|js|mjs|md|json|yaml|yml|service|sqlite)\b")
RISK = re.compile(r"\b(security|auth|migration|concurrency|payment|deploy)\b",
                  re.IGNORECASE)
TEST = re.compile(r"\b(test|pytest|coverage|invariant)\b", re.IGNORECASE)
MODES = ("swarm_solo", "swarm_relay", "swarm_sequential", "swarm_convergence",
         "swarm_sidekick", "swarm_verifier", "swarm_reviewer", "swarm_batch",
         "swarm_rsi", "swarm_system", "swarm_phased", "swarm_tasktree")


@dataclass(frozen=True)
class Calibration:
    complexity: int
    mode: str
    reasons: List[str]

    def as_dict(self) -> Dict[str, Any]:
        return {"complexity": self.complexity, "mode": self.mode,
                "reasons": list(self.reasons)}


def calibrate(description: str) -> Calibration:
    text = (description or "").strip()
    if not text:
        raise ValueError("description is required")
    score = 0
    reasons: List[str] = []
    words = len(text.split())
    if words > 120:
        score += 2
        reasons.append("long description (%d words)" % words)
    elif words > 40:
        score += 1
        reasons.append("medium description (%d words)" % words)
    files = sorted(set(FILE.findall(text)))
    if len(files) >= 3:
        score += 2
        reasons.append("%d files named" % len(files))
    elif files:
        score += 1
        reasons.append("%d file named" % len(files))
    if RISK.search(text):
        score += 2
        reasons.append("risk word present")
    if TEST.search(text):
        score += 1
        reasons.append("verification expected")
    if "migration" in text.lower():
        score += 1
        reasons.append("migration adds blast radius")
    if score <= 1:
        mode = "swarm_solo"
    elif score <= 3:
        mode = "swarm_convergence"
    else:
        mode = "swarm_rsi" if "benchmark" in text.lower() else "swarm_convergence"
    return Calibration(score, mode, reasons or ["no signals; smallest loop"])
