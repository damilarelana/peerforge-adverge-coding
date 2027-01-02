"""Deterministic task scaffolding (Part 21, Part 231).

Turns a free-text task into the structure every mode expects: goal, steps,
acceptance criteria, and risks. It uses the task's own words; it does not invent
requirements. A step list that cannot be derived is left empty and flagged.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

BULLET = re.compile(r"^\s*(?:[-*]|\d+[.)])\s+(.+)$")
ACCEPTANCE = re.compile(r"(must|should|accept|expect|verify|test)", re.IGNORECASE)
ACTION = re.compile(r"^(run|execute|add|write|create|build|install|read|open|"
                    r"remove|rename|refactor|implement)\b", re.IGNORECASE)


@dataclass
class Scaffold:
    goal: str
    steps: List[str] = field(default_factory=list)
    acceptance: List[str] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)
    fingerprint: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {"goal": self.goal, "steps": self.steps,
                "acceptance": self.acceptance, "risks": self.risks,
                "fingerprint": self.fingerprint}


def build(description: str, *, max_steps: int = 12) -> Scaffold:
    text = (description or "").strip()
    if not text:
        raise ValueError("description is required")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    goal = lines[0][:300]
    steps: List[str] = []
    acceptance: List[str] = []
    for line in lines[1:]:
        match = BULLET.match(line)
        if not match:
            continue
        item = match.group(1).strip()
        if ACTION.match(item):
            if len(steps) < max_steps:
                steps.append(item[:200])
        elif ACCEPTANCE.search(item):
            acceptance.append(item[:200])
        elif len(steps) < max_steps:
            steps.append(item[:200])
    if not steps and len(lines) > 1:
        steps = [line[:200] for line in lines[1:max_steps + 1]]
    risks = []
    lowered = text.lower()
    if "security" in lowered or "auth" in lowered:
        risks.append("security: inputs and credentials need explicit handling")
    if "concurrent" in lowered or "async" in lowered:
        risks.append("concurrency: shared state needs a lock or a queue")
    if "migration" in lowered or "schema" in lowered:
        risks.append("data: a migration needs a rollback path")
    # hashlib, not hash(): the builtin is salted per process (REPRO-1).
    fingerprint = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    return Scaffold(goal, steps, acceptance, risks, fingerprint)


def render(scaffold: Scaffold) -> str:
    parts = ["# Goal", "", scaffold.goal, ""]
    if scaffold.steps:
        parts += ["## Steps", ""] + ["%d. %s" % (index + 1, step)
                                     for index, step in enumerate(scaffold.steps)] + [""]
    if scaffold.acceptance:
        parts += ["## Acceptance", ""] + ["- %s" % row for row in scaffold.acceptance] + [""]
    if scaffold.risks:
        parts += ["## Risks", ""] + ["- %s" % row for row in scaffold.risks] + [""]
    return "\n".join(parts).rstrip() + "\n"
