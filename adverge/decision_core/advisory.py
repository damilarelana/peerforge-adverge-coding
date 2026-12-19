"""Advisory review of an SVG artifact, with an append-only decision record.

The artifact is rasterized first because the typed decision backend reads an
image. Every outcome is advisory: this module never accepts, rejects, deletes or
rewrites the artifact, and an absent renderer/engine is a typed ``unavailable``.
"""
from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any, Dict

DECISIONS = ("acknowledge", "dismiss")


def review_svg(svg_text: Any, *, backend: Any = None,
               subject: str = "the artifact", min_confidence: float = 0.5
               ) -> Dict[str, Any]:
    """Rasterize ``svg_text`` and run the shared advisory image contract."""
    from adverge.svg_raster import render_svg

    raster = render_svg(svg_text)
    if not raster.get("ok"):
        return {"ok": False, "advisory": True, "authorized_action": False,
                "unavailable": True,
                "reason": str(raster.get("reason") or "unavailable")}
    if backend is None:
        from .backends import OllamaTypedBackend
        backend = OllamaTypedBackend()
    status = backend.available()
    if not status.get("ok"):
        return {"ok": False, "advisory": True, "authorized_action": False,
                "unavailable": True,
                "reason": str(status.get("reason") or "unavailable")}
    handle = None
    try:
        handle = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        handle.write(raster["png"])
        handle.close()
        from .artifact_qa import review_artifact
        from .policy import DecisionCache

        result = review_artifact(
            backend, Path(handle.name), subject=subject,
            min_confidence=float(min_confidence),
            cache=DecisionCache(ttl_seconds=300.0))
    finally:
        if handle is not None:
            try:
                os.unlink(handle.name)
            except OSError:
                pass
    return {"ok": bool(result.get("ok")), "advisory": True,
            "authorized_action": False,
            "model": str(getattr(backend, "model_id", "")),
            "review": result}


def record_decision(path: Path | str, *, artifact_id: str, decision: str,
                    run_id: str = "") -> Dict[str, Any]:
    """Append one acknowledge/dismiss row. Never changes the artifact."""
    value = str(decision or "").strip().lower()
    if value not in DECISIONS:
        return {"ok": False, "reason": "unknown_decision",
                "allowed": list(DECISIONS)}
    ident = str(artifact_id or "").strip()
    if not ident:
        return {"ok": False, "reason": "missing_artifact_id"}
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    row = {"artifact_id": ident, "decision": value,
           "run_id": str(run_id or ""), "recorded_at": time.time(),
           "advisory": True, "authorized_action": False}
    with target.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, sort_keys=True) + "\n")
    return {"ok": True, "recorded": row}
