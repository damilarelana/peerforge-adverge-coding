"""Continuity scripts package (Part 357).

Exposes the script directory and a helper to list the verification scripts. No
script runs at import time.
"""
from pathlib import Path
from typing import List

ROOT = Path(__file__).resolve().parents[2] / "scripts"


def available() -> List[str]:
    if not ROOT.is_dir():
        return []
    return sorted(path.name for path in ROOT.glob("*.py"))


__all__ = ["ROOT", "available"]
