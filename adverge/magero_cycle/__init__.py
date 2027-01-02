"""Magero cycle package (Part 138).

Re-exports the cycle runner and declares the phase list. Importing has no side
effects.
"""
from adverge.magero.cycle import run

PHASES = ("improve", "measure", "check")

__all__ = ["run", "PHASES"]
