"""RSI templates for focus tuning (Part 165).

Summarises whether redirects changed behaviour and proposes bounded threshold
adjustments from a discovery log. An empty or unreadable log yields no proposal.
"""
from __future__ import annotations

import json
from pathlib import Path
from statistics import median
from typing import Any, Dict, Iterable, List


def _events(path: Path | str) -> Iterable[Dict[str, Any]]:
    target = Path(path)
    if not target.is_file():
        return []
    rows = []
    for line in target.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    return rows


def summarize_redirect_effectiveness(discovery_log: Path | str) -> Dict[str, Any]:
    redirects = [row for row in _events(discovery_log)
                 if row.get("kind") == "focus_redirect"]
    if not redirects:
        return {"redirects": 0, "effective": 0, "rate": None, "observed": False}
    effective = sum(1 for row in redirects if row.get("realigned"))
    return {"redirects": len(redirects), "effective": effective,
            "rate": round(effective / len(redirects), 4), "observed": True}


def propose_rsi_adjustments(discovery_log: Path | str, config: Dict[str, Any]) -> List[Dict[str, Any]]:
    summary = summarize_redirect_effectiveness(discovery_log)
    cfg = ((config or {}).get("sentinel", {}) or {}).get("focus", {}) or {}
    if not summary["observed"] or summary["redirects"] < int(cfg.get("min_redirect_samples", 3)):
        return []
    current = float(cfg.get("drift_similarity_threshold", 0.15))
    proposals = []
    if summary["rate"] < 0.5:
        proposals.append({"parameter": "drift_similarity_threshold",
                          "from": current, "to": round(min(0.4, current + 0.05), 2),
                          "reason": "redirects rarely realigned; widen drift band"})
    elif summary["rate"] > 0.8:
        proposals.append({"parameter": "drift_similarity_threshold",
                          "from": current, "to": round(max(0.05, current - 0.05), 2),
                          "reason": "redirects usually realign; tighten drift band"})
    return proposals
