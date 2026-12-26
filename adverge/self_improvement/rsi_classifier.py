"""RSI delta classification (Part 141).

Classifies an improvement delta against a noise band: better, worse, or flat. A
flat result is never reported as an improvement.
"""
from __future__ import annotations

from typing import Any, Dict


def classify(delta: float, *, noise: float = 0.01) -> Dict[str, Any]:
    if noise < 0:
        raise ValueError("noise must be non-negative")
    label = "better" if delta > noise else "worse" if delta < -noise else "flat"
    return {"delta": round(float(delta), 6), "noise": noise,
            "label": label, "improved": label == "better"}
