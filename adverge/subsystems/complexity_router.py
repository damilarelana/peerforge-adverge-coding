"""Deterministic, keyword-based mode suggestion (CMPX-1..4, Part 3.6.2).

The router only suggests. It never changes the selected mode (Lock 6).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Tuple

COMPLEXITY_KEYWORDS = {
    "low": ["print", "hello", "readme", "comment", "rename", "format",
            "docstring", "example", "snippet", "one-liner", "single function",
            "small", "simple", "trivial", "argparse", "basic", "starter"],
    "medium": ["api", "endpoint", "rest", "database", "sql", "cli", "parser",
               "validation", "auth", "middleware", "tests", "coverage",
               "refactor", "bug", "fix", "feature", "module", "class",
               "error handling"],
    "high": ["security", "encryption", "crypto", "cve", "distributed", "consensus",
             "concurrent", "parallel", "deadlock", "race", "proof", "theorem",
             "formal", "zero-knowledge", "optimization", "critical", "crash-safe",
             "multi-threaded", "adversarial", "protocol", "signature"],
}
DEFAULT_BAND = "medium"
DEFAULT_MODE_MAP = {"low": "swarm_solo", "medium": "swarm_convergence",
                    "high": "swarm_sidekick"}


def score_task(task_description: str, bands: Dict[str, int]) -> Tuple[str, int]:
    task_lower = (task_description or "").lower()
    score = sum(1 for keywords in COMPLEXITY_KEYWORDS.values()
                for kw in keywords if kw in task_lower)
    if score <= int(bands.get("low", 3)):
        return "low", score
    if score <= int(bands.get("medium", 8)):
        return "medium", score
    return "high", score


def suggest_mode(task_description: str, config: dict) -> Dict:
    cfg = config.get("complexity_router", {}) if isinstance(config, dict) else {}
    if not cfg.get("enabled", False):
        return {"enabled": False}
    try:
        bands = cfg.get("bands", {"low": 3, "medium": 8, "high": 15})
        mode_map = cfg.get("mode_map", DEFAULT_MODE_MAP)
        band, score = score_task(task_description, bands)
        return {
            "enabled": True,
            "complexity": band,
            "score": score,
            "suggested_mode": mode_map.get(band, DEFAULT_MODE_MAP[DEFAULT_BAND]),
            "source": "complexity_router",
        }
    except Exception as exc:  # fail-open: telemetry only
        return {"enabled": False, "error": str(exc)}


def write_suggestion(task_dir: Path, suggestion: Dict) -> Path:
    path = Path(task_dir) / "complexity_suggestion.json"
    path.write_text(json.dumps(suggestion, indent=2, sort_keys=True), encoding="utf-8")
    return path