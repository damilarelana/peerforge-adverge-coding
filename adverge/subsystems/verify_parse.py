"""Deterministic parsing of tool output (Part 3.7.1a).

Every parser returns a typed result or ``None``. A parser that cannot find its
marker returns ``None`` (fail closed at the caller); it never guesses a pass.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

_RADON_TOTAL = re.compile(r"^(\d+)\s+blocks", re.MULTILINE)
_MYPY_COUNT = re.compile(r"Found (\d+) error", re.IGNORECASE)
_RUFF_JSON_ROW = re.compile(r"^\s*(\S+\.py):(\d+):(\d+): (\w+) (\S+) (.*)$")


def parse_pytest_exit(code: int) -> Dict[str, Any]:
    """Map pytest's exit code to a typed meaning (0 pass, 5 no tests)."""
    meanings = {
        0: "passed", 1: "failed", 2: "interrupted", 3: "internal_error",
        4: "usage_error", 5: "no_tests_collected",
    }
    return {"exit": code, "meaning": meanings.get(code, "unknown"),
            "passed": code == 0}


def parse_radon_json(raw: str) -> Optional[Dict[str, float]]:
    """Average and max cyclomatic complexity from ``radon cc -j``."""
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    scores: List[float] = []
    for blocks in data.values() if isinstance(data, dict) else []:
        if not isinstance(blocks, list):
            continue
        for block in blocks:
            value = block.get("complexity") if isinstance(block, dict) else None
            if isinstance(value, (int, float)):
                scores.append(float(value))
    if not scores:
        return None
    return {"average": round(sum(scores) / len(scores), 3),
            "max": max(scores), "blocks": len(scores)}


def parse_mypy_output(raw: str) -> Dict[str, Any]:
    """Success means zero errors; an unparsable report fails closed."""
    if "Success: no issues found" in raw:
        return {"exit": 0, "errors": 0, "raw": raw[-500:]}
    match = _MYPY_COUNT.search(raw)
    if match:
        errors = int(match.group(1))
        return {"exit": 1 if errors else 0, "errors": errors, "raw": raw[-500:]}
    return {"exit": 1, "errors": -1, "raw": raw[-500:], "parsed": False}


def parse_ruff_output(raw: str) -> Dict[str, Any]:
    """Ruff ``--output-format json`` first, line text second, unparsable fails."""
    text = raw.strip()
    if not text:
        return {"exit": 0, "violations": 0, "raw": ""}
    try:
        rows = json.loads(text)
        if isinstance(rows, list):
            return {"exit": 1 if rows else 0, "violations": len(rows),
                    "raw": text[-500:]}
    except ValueError:
        pass
    rows = [line for line in text.splitlines() if _RUFF_JSON_ROW.match(line)]
    if rows:
        return {"exit": 1, "violations": len(rows), "raw": text[-500:]}
    return {"exit": 1, "violations": -1, "raw": text[-500:], "parsed": False}


def parse_coverage_json(raw: str) -> Optional[Dict[str, float]]:
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    totals = data.get("totals") if isinstance(data, dict) else None
    if not isinstance(totals, dict) or "percent_covered" not in totals:
        return None
    return {"percent": float(totals["percent_covered"]),
            "line": float(totals.get("percent_covered", 0.0)) / 100.0}


def parse_required(result: Optional[Dict[str, Any]], name: str) -> Dict[str, Any]:
    """Wrap a parser result: ``parsed=False`` is a hard failure for the caller."""
    if result is None:
        return {"tool": name, "parsed": False, "exit": 1}
    out = dict(result)
    out.setdefault("parsed", True)
    out["tool"] = name
    return out