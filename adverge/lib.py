"""Stage extraction, mode resolution, and category inference (Parts 3.6, 5).

``infer_domain`` is a pure deterministic function (REPRO-1). ``extract_stages``
splits a task description into ordered stages; ``resolve_mode`` applies the
documented precedence (session_config > config > default).
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional

from adverge.modes.aliases import normalize_mode
from adverge.modes.registry import PORTED_MODES

CATEGORY_KEYWORDS = {
    "api": ["api", "endpoint", "rest", "http", "request", "response", "json"],
    "database": ["sql", "database", "db", "query", "index", "migration", "schema"],
    "cli": ["cli", "command", "terminal", "console", "argv", "argparse"],
    "security": ["security", "auth", "encryption", "crypto", "hash", "signature", "cve"],
    "async": ["async", "await", "concurrent", "parallel", "thread"],
    "parsing": ["parse", "grammar", "lexer", "ast", "token", "regex"],
    "algorithms": ["algorithm", "sort", "search", "graph", "tree", "dp", "recursion"],
    "data_structures": ["list", "dict", "set", "queue", "stack", "heap", "tree"],
    "testing": ["test", "assert", "mock", "stub", "coverage"],
    "devops": ["deploy", "docker", "kubernetes", "ci", "cd", "pipeline"],
}
DEFAULT_CATEGORY = "general"
VALID_MODES = PORTED_MODES

_STAGE_LINE = re.compile(r"^\s*(?:[-*]|\d+[.)])\s+(.+?)\s*$")
_STAGE_HEADING = re.compile(r"^\s*#{2,3}\s+(?:stage|step|phase)\s*\d*[:.\-]?\s*(.+)$",
                            re.IGNORECASE)


def infer_domain(task_description: str) -> str:
    """Deterministically infer the task category from keyword hits."""
    task_lower = (task_description or "").lower()
    scores: Dict[str, int] = {}
    for category, keywords in CATEGORY_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in task_lower)
        if score:
            scores[category] = score
    if not scores:
        return DEFAULT_CATEGORY
    return max(scores, key=lambda key: (scores[key], -list(CATEGORY_KEYWORDS).index(key)))


def extract_stages(task_description: str, *, bullets: bool = True) -> List[str]:
    """Split a task into ordered stages.

    A stage is an explicit ``Stage N``/``Step N`` heading, or (when ``bullets``
    is true) a top-level list item. Requirement bullets in a plain task are not
    workflow stages, so convergence passes ``bullets=False``. A task with no
    explicit stage marker is a single stage equal to the description.
    """
    stages: List[str] = []
    for line in (task_description or "").splitlines():
        match = _STAGE_HEADING.match(line)
        if not match and bullets:
            match = _STAGE_LINE.match(line)
        if match:
            text = match.group(1).strip()
            if text:
                stages.append(text)
    if not stages:
        # A task with no explicit stage markers is one stage. Using only the
        # first line here silently discarded the code fences and tests that
        # make the task executable (found by the swarm_convergence integration test).
        text = (task_description or "").strip()
        if text:
            stages.append(text)
    return stages


def resolve_mode(config: Mapping[str, Any],
                 session_config: Optional[Mapping[str, Any]] = None) -> str:
    """session_config.mode > config.mode > swarm_convergence (CMPX-4, Lock 6)."""
    session_config = session_config or {}
    mode = (session_config.get("mode") or config.get("mode")
            or "swarm_convergence")
    # Legacy ids stay readable forever and every ingress canonicalises before
    # dispatch. An unknown name passes through so the caller can refuse it
    # with ``registry.refusal_for`` instead of running the default mode.
    return normalize_mode(mode)


def stage_id(index: int, round_num: int, phase: int) -> str:
    """Canonical node id: ``S<stage>_R<round>_P<phase>``."""
    return "S%d_R%d_P%d" % (index, round_num, phase)


def agent_node(stage: int, round_num: int, phase: int, agent_id: str) -> str:
    return "%s_%s" % (stage_id(stage, round_num, phase), agent_id)