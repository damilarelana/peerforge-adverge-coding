#!/usr/bin/env python3
# adverge/native/graph.py — PART 366 §366.2
"""Swarm/structural graph bindings. `structural_convergence` and `swarm_graph`
remain the authority: these return the same values or None."""
from __future__ import annotations

from typing import Any, Dict, Mapping, Optional, Sequence

from . import envelope, loader

MIN_NATIVE_BYTES = 65_536



# Measured on this host, same input both ways:
#
#     14-byte output   native 11.1 us    python  1.1 us    (native 10x slower)
#     90 KB output     native  0.3 ms    python  0.9 ms    (native 2.9x faster)
#
# The win here is thinner than canon's, so the gate is higher than canon's 32 KB:
# below 64 KB of text the Python walk runs and the caller's fallback is unchanged.

def signature(text: str) -> Optional[str]:
    if len(text.encode("utf-8", "ignore")) < MIN_NATIVE_BYTES:
        return None
    lib = loader.get("graph")
    if lib is None:
        return None
    lib.pf_graph_signature.restype = envelope.PfBuf
    payload, length = envelope.to_input(lib, {"text": text or ""})
    return envelope.read(lib, lib.pf_graph_signature(payload, length))


def report(outputs: Mapping[str, str], *, threshold: float = 0.7) -> Optional[Dict[str, Any]]:
    lib = loader.get("graph")
    if lib is None:
        return None
    lib.pf_graph_report.restype = envelope.PfBuf
    payload, length = envelope.to_input(
        lib, {"outputs": dict(outputs), "threshold": float(threshold)})
    return envelope.read(lib, lib.pf_graph_report(payload, length))


def analyse(nodes: Sequence[str], edges: Sequence[Mapping[str, str]]) -> Optional[Dict[str, Any]]:
    lib = loader.get("graph")
    if lib is None:
        return None
    lib.pf_graph_analyse.restype = envelope.PfBuf
    payload, length = envelope.to_input(lib, {
        "nodes": list(nodes),
        "edges": [{"from": str(e["from"]), "to": str(e["to"])} for e in edges],
    })
    return envelope.read(lib, lib.pf_graph_analyse(payload, length))
