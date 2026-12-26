"""Detector registry (Part 325).

Only registered detectors run, and only enabled ones. Adding a detector is an
explicit call; there is no import-time discovery and no silent default set.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List

from adverge.sentinel.base import Detector, Observation


class DetectorRegistry:
    def __init__(self, detectors: Iterable[Detector] = ()):
        self._detectors: Dict[str, Detector] = {}
        for detector in detectors:
            self.register(detector)

    def register(self, detector: Detector) -> None:
        if detector.name in self._detectors:
            raise ValueError("detector already registered: %s" % detector.name)
        self._detectors[detector.name] = detector

    def disable(self, name: str) -> bool:
        detector = self._detectors.get(name)
        if detector is None:
            return False
        if hasattr(detector, "enabled"):
            detector.enabled = False
        return True

    def enable(self, name: str) -> bool:
        detector = self._detectors.get(name)
        if detector is None:
            return False
        if hasattr(detector, "enabled"):
            detector.enabled = True
        return True

    def get(self, name: str) -> Detector | None:
        return self._detectors.get(name)

    def names(self) -> List[str]:
        return sorted(self._detectors)

    def run(self, observation: Observation) -> Dict[str, Any]:
        signals: List[Dict[str, Any]] = []
        errors: List[Dict[str, str]] = []
        for name, detector in sorted(self._detectors.items()):
            if not detector.healthy():
                continue
            try:
                for signal in detector.observe(observation):
                    row = dict(signal)
                    row.setdefault("source", name)
                    signals.append(row)
            except Exception as exc:
                errors.append({"detector": name,
                               "error": "%s: %s" % (type(exc).__name__, exc)})
        return {"signals": signals, "errors": errors}