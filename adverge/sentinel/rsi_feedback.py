"""RSI feedback (Part 325).

Classifies an RSI delta against a noise band and records it. A flat delta is not
an improvement.
"""
from __future__ import annotations

from typing import Any, Dict


def classify(delta: float, *, noise: float = 0.01) -> Dict[str, Any]:
    if noise < 0:
        raise ValueError("noise must be non-negative")
    label = "better" if delta > noise else "worse" if delta < -noise else "flat"
    return {"delta": round(float(delta), 6), "label": label,
            "improved": label == "better"}
