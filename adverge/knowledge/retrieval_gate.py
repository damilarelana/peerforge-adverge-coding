"""Retrieval gate (Part 48.1) — decide whether memory retrieval is worth it."""
from __future__ import annotations

import re
from typing import Any, Dict, Mapping, Tuple

MIN_DESCRIPTION = 40


def should_retrieve(task_description: str, config: Mapping[str, Any]
                    ) -> Tuple[bool, str]:
    """Return ``(retrieve, query)``. Deterministic; no network."""
    meta = config.get("meta", {}) if isinstance(config, Mapping) else {}
    gate = meta.get("retrieval_gate", {}) if isinstance(meta, dict) else {}
    if not isinstance(gate, dict) or not gate.get("enabled", True):
        return False, ""
    text = (task_description or "").strip()
    if len(text) < MIN_DESCRIPTION:
        return False, ""
    words = re.findall(r"[A-Za-z][A-Za-z0-9_]{3,}", text)
    query = " ".join(dict.fromkeys(words))[:500]
    return True, query