"""Trapped-photon harness (Part 139).

Models a photon bouncing between mirrors with a reflection budget and reports
the remaining energy. A zero reflectivity ends the run immediately.
"""
from __future__ import annotations

from typing import Any, Dict


def simulate(*, bounces: int, reflectivity: float, initial_energy: float = 1.0) -> Dict[str, Any]:
    if bounces < 0 or not 0.0 <= reflectivity <= 1.0:
        raise ValueError("invalid bounces or reflectivity")
    if initial_energy <= 0:
        raise ValueError("energy must be positive")
    energy = initial_energy
    for _ in range(bounces):
        energy *= reflectivity
        if energy <= 1e-12:
            break
    return {"bounces": bounces, "reflectivity": reflectivity,
            "energy": energy, "escaped": energy <= 1e-12}
