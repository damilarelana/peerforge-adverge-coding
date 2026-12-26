"""Overlay engine (Part 223, Part 341).

Overlays are layers, not routes. The engine enforces that: an overlay with a
route is rejected, because a layer that becomes a destination breaks the surface
register. Overlays are computed on demand and never mutate the subject.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterable, List

Compute = Callable[[Any], Any]


class OverlayError(ValueError):
    """An overlay is malformed or the layer is not registered."""


@dataclass
class Overlay:
    id: str
    label: str
    compute: Compute
    enabled: bool = True
    route: str = ""

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise OverlayError("overlay id is required")
        if self.route:
            raise OverlayError("overlays have no route (Part 341); %s declares %r"
                               % (self.id, self.route))
        if not callable(self.compute):
            raise OverlayError("overlay %s has no compute function" % self.id)


class OverlayEngine:
    def __init__(self, overlays: Iterable[Overlay] = ()):
        self._overlays: Dict[str, Overlay] = {}
        for overlay in overlays:
            self.register(overlay)

    def register(self, overlay: Overlay) -> None:
        if overlay.id in self._overlays:
            raise OverlayError("overlay already registered: %s" % overlay.id)
        self._overlays[overlay.id] = overlay

    def enable(self, overlay_id: str, enabled: bool = True) -> None:
        overlay = self._overlays.get(overlay_id)
        if overlay is None:
            raise OverlayError("unknown overlay: %s" % overlay_id)
        overlay.enabled = bool(enabled)

    def apply(self, subject: Any, *, only: Iterable[str] | None = None) -> Dict[str, Any]:
        wanted = set(only) if only is not None else None
        layers: Dict[str, Any] = {}
        errors: Dict[str, str] = {}
        for overlay_id, overlay in sorted(self._overlays.items()):
            if wanted is not None and overlay_id not in wanted:
                continue
            if not overlay.enabled:
                continue
            try:
                layers[overlay_id] = overlay.compute(subject)
            except Exception as exc:
                errors[overlay_id] = "%s: %s" % (type(exc).__name__, exc)
        return {"layers": layers, "errors": errors,
                "applied": sorted(layers), "failed": sorted(errors)}

    def list(self, *, enabled_only: bool = False) -> List[Dict[str, Any]]:
        rows = [{"id": overlay.id, "label": overlay.label,
                 "enabled": overlay.enabled, "route": ""}
                for overlay in self._overlays.values()]
        if enabled_only:
            rows = [row for row in rows if row["enabled"]]
        return sorted(rows, key=lambda row: row["id"])